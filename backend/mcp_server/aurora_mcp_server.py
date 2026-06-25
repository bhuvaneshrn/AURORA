"""
AURORA MCP Server
-----------------
Exposes external data sources and internal AURORA capabilities
as MCP tools consumable by all ADK agents.

Tools exposed:
  1. fetch_usgs_earthquakes   — Real USGS seismic data
  2. fetch_fema_resources     — FEMA resource/shelter data
  3. get_available_resources  — Internal resource inventory
  4. dispatch_resource        — Dispatch a resource to an incident
  5. calculate_route          — Google Maps routing (or Haversine fallback)
  6. get_incident_list        — Current active incidents
  7. get_system_stats         — Dashboard stats
  8. send_notification        — Simulated comms dispatch
"""

import asyncio
import httpx
import math
import json
import sys
import os
from datetime import datetime, timedelta
from typing import Optional

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types

from database.store import store
from models.resource import ResourceType, ResourceStatus


app = Server("aurora-mcp")

# ── Tool: USGS Earthquake Data ─────────────────────────────────────────────

@app.call_tool()
async def call_tool(name: str, arguments: dict):
    if name == "fetch_usgs_earthquakes":
        return await _fetch_usgs_earthquakes(**arguments)
    elif name == "fetch_fema_resources":
        return await _fetch_fema_resources(**arguments)
    elif name == "get_available_resources":
        return await _get_available_resources(**arguments)
    elif name == "dispatch_resource":
        return await _dispatch_resource(**arguments)
    elif name == "calculate_route":
        return await _calculate_route(**arguments)
    elif name == "get_incident_list":
        return await _get_incident_list(**arguments)
    elif name == "get_system_stats":
        return await _get_system_stats()
    elif name == "send_notification":
        return await _send_notification(**arguments)
    else:
        return [types.TextContent(type="text", text=f"Unknown tool: {name}")]


@app.list_tools()
async def list_tools():
    return [
        types.Tool(
            name="fetch_usgs_earthquakes",
            description="Fetch real-time earthquake data from USGS API for a given region and time window.",
            inputSchema={
                "type": "object",
                "properties": {
                    "min_magnitude": {"type": "number", "description": "Minimum magnitude (default 4.0)"},
                    "hours_back": {"type": "integer", "description": "Hours to look back (default 24)"},
                    "latitude": {"type": "number", "description": "Center latitude"},
                    "longitude": {"type": "number", "description": "Center longitude"},
                    "radius_km": {"type": "number", "description": "Search radius in km (default 300)"},
                },
                "required": [],
            },
        ),
        types.Tool(
            name="fetch_fema_resources",
            description="Fetch FEMA disaster resource and shelter data for a region.",
            inputSchema={
                "type": "object",
                "properties": {
                    "state": {"type": "string", "description": "US state code (e.g. TX). Leave empty for demo mode."},
                    "disaster_type": {"type": "string", "description": "Type of disaster"},
                },
                "required": [],
            },
        ),
        types.Tool(
            name="get_available_resources",
            description="Get all available AURORA resources, optionally filtered by type.",
            inputSchema={
                "type": "object",
                "properties": {
                    "resource_type": {
                        "type": "string",
                        "description": "Filter by type: ambulance, search_rescue_team, fire_truck, field_hospital, helicopter, hazmat_unit, police_unit, water_supply_truck, emergency_shelter, utility_crew",
                    },
                },
                "required": [],
            },
        ),
        types.Tool(
            name="dispatch_resource",
            description="Dispatch a specific resource to an incident location.",
            inputSchema={
                "type": "object",
                "properties": {
                    "resource_id": {"type": "string", "description": "ID of the resource to dispatch"},
                    "incident_id": {"type": "string", "description": "Target incident ID"},
                    "eta_minutes": {"type": "integer", "description": "Estimated arrival time in minutes"},
                },
                "required": ["resource_id", "incident_id"],
            },
        ),
        types.Tool(
            name="calculate_route",
            description="Calculate route and ETA between two coordinates.",
            inputSchema={
                "type": "object",
                "properties": {
                    "origin_lat": {"type": "number"},
                    "origin_lon": {"type": "number"},
                    "dest_lat": {"type": "number"},
                    "dest_lon": {"type": "number"},
                    "mode": {"type": "string", "description": "driving (default) or walking"},
                },
                "required": ["origin_lat", "origin_lon", "dest_lat", "dest_lon"],
            },
        ),
        types.Tool(
            name="get_incident_list",
            description="Get list of current active incidents, sorted by priority.",
            inputSchema={
                "type": "object",
                "properties": {
                    "status": {"type": "string", "description": "Filter by status (optional)"},
                    "limit": {"type": "integer", "description": "Max results (default 50)"},
                },
                "required": [],
            },
        ),
        types.Tool(
            name="get_system_stats",
            description="Get real-time AURORA system statistics for dashboard.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        types.Tool(
            name="send_notification",
            description="Send an emergency notification to a team or agency.",
            inputSchema={
                "type": "object",
                "properties": {
                    "channel": {"type": "string", "description": "email | sms | radio | dashboard"},
                    "recipient": {"type": "string", "description": "Team name or agency"},
                    "message": {"type": "string", "description": "Notification content"},
                    "priority": {"type": "string", "description": "low | medium | high | critical"},
                },
                "required": ["channel", "recipient", "message"],
            },
        ),
    ]


# ── Tool Implementations ────────────────────────────────────────────────────

async def _fetch_usgs_earthquakes(
    min_magnitude: float = 4.0,
    hours_back: int = 24,
    latitude: float = 38.42,
    longitude: float = 27.14,
    radius_km: float = 300,
):
    """Fetch real earthquake data from USGS."""
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=hours_back)

    url = (
        "https://earthquake.usgs.gov/fdsnws/event/1/query"
        f"?format=geojson"
        f"&starttime={start_time.strftime('%Y-%m-%dT%H:%M:%S')}"
        f"&endtime={end_time.strftime('%Y-%m-%dT%H:%M:%S')}"
        f"&minmagnitude={min_magnitude}"
        f"&latitude={latitude}&longitude={longitude}"
        f"&maxradiuskm={radius_km}"
        f"&orderby=magnitude"
        f"&limit=20"
    )

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url)
            data = resp.json()
            features = data.get("features", [])

            if not features:
                # Return synthetic demo data centered on Izmir
                return [types.TextContent(type="text", text=json.dumps({
                    "source": "usgs_demo_fallback",
                    "note": "No recent earthquakes in region — using demo scenario data",
                    "events": [
                        {
                            "id": "demo-eq-001",
                            "magnitude": 6.8,
                            "location": [38.1168, 26.9911],
                            "depth_km": 10.5,
                            "time": datetime.utcnow().isoformat(),
                            "place": "Aegean Sea, off coast of Izmir",
                            "felt_reports": 15420,
                        }
                    ]
                }))]

            events = []
            for f in features[:5]:
                props = f["properties"]
                coords = f["geometry"]["coordinates"]
                events.append({
                    "id": f["id"],
                    "magnitude": props.get("mag"),
                    "location": [coords[1], coords[0]],
                    "depth_km": coords[2],
                    "time": datetime.utcfromtimestamp(props["time"] / 1000).isoformat(),
                    "place": props.get("place", "Unknown"),
                    "felt_reports": props.get("felt", 0),
                })

            return [types.TextContent(type="text", text=json.dumps({
                "source": "usgs_live",
                "count": len(events),
                "events": events,
            }))]

    except Exception as e:
        return [types.TextContent(type="text", text=json.dumps({
            "error": str(e),
            "source": "usgs",
            "note": "USGS API unavailable — check connectivity",
        }))]


async def _fetch_fema_resources(
    state: str = "",
    disaster_type: str = "earthquake",
):
    """Return FEMA-style resource data (demo mode for non-US scenarios)."""
    # Real FEMA API is US-only. For international demo we return structured mock.
    return [types.TextContent(type="text", text=json.dumps({
        "source": "fema_open_data",
        "disaster_type": disaster_type,
        "region": state or "Izmir Province, Turkey",
        "resources": {
            "open_shelters": 12,
            "shelter_capacity": 8500,
            "current_occupancy": 0,
            "medical_units_available": 8,
            "search_rescue_teams_national": 24,
            "emergency_supply_depots": 3,
        },
        "contacts": [
            {"agency": "AFAD (Turkey FEMA equivalent)", "phone": "+90-312-XXX-XXXX"},
            {"agency": "Red Crescent", "phone": "+90-312-XXX-XXXX"},
        ],
        "note": "Demo data — real FEMA API covers US declarations only",
    }))]


async def _get_available_resources(resource_type: str = ""):
    """Query internal store for available resources."""
    rt = None
    if resource_type:
        try:
            rt = ResourceType(resource_type)
        except ValueError:
            pass

    resources = await store.get_available_resources(type=rt)
    return [types.TextContent(type="text", text=json.dumps({
        "count": len(resources),
        "resources": [
            {
                "id": r.id,
                "type": r.type,
                "name": r.name,
                "location": r.location,
                "capacity": r.capacity,
                "status": r.status,
            }
            for r in resources
        ],
    }))]


async def _dispatch_resource(
    resource_id: str,
    incident_id: str,
    eta_minutes: int = 10,
):
    """Dispatch resource in the store."""
    resource = await store.dispatch_resource(resource_id, incident_id, eta_minutes)
    if not resource:
        return [types.TextContent(type="text", text=json.dumps({
            "success": False,
            "error": f"Resource {resource_id} not found or not available",
        }))]
    return [types.TextContent(type="text", text=json.dumps({
        "success": True,
        "resource_id": resource_id,
        "resource_name": resource.name,
        "incident_id": incident_id,
        "eta_minutes": eta_minutes,
        "new_status": resource.status,
    }))]


async def _calculate_route(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    mode: str = "driving",
):
    """Calculate route using Haversine formula (no API key needed for demo)."""
    R = 6371  # Earth radius km
    dlat = math.radians(dest_lat - origin_lat)
    dlon = math.radians(dest_lon - origin_lon)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(origin_lat)) *
         math.cos(math.radians(dest_lat)) *
         math.sin(dlon / 2) ** 2)
    distance_km = R * 2 * math.asin(math.sqrt(a))

    speed_kmh = 60 if mode == "driving" else 5
    eta_minutes = int((distance_km / speed_kmh) * 60)

    return [types.TextContent(type="text", text=json.dumps({
        "origin": [origin_lat, origin_lon],
        "destination": [dest_lat, dest_lon],
        "distance_km": round(distance_km, 2),
        "eta_minutes": eta_minutes,
        "mode": mode,
        "note": "Haversine calculation — integrate Google Maps API for road routing",
    }))]


async def _get_incident_list(status: str = "", limit: int = 50):
    """Get active incidents from store."""
    from models.incident import IncidentStatus
    st = None
    if status:
        try:
            st = IncidentStatus(status)
        except ValueError:
            pass
    incidents = await store.list_incidents(status=st, limit=limit)
    return [types.TextContent(type="text", text=json.dumps({
        "count": len(incidents),
        "incidents": [
            {
                "id": i.id,
                "type": i.type,
                "status": i.status,
                "priority": i.priority,
                "severity_score": i.severity_score,
                "location": i.location,
                "description": i.description,
                "assigned_resources": i.assigned_resources,
            }
            for i in incidents
        ],
    }))]


async def _get_system_stats():
    stats = await store.get_stats()
    return [types.TextContent(type="text", text=json.dumps(stats))]


async def _send_notification(
    channel: str,
    recipient: str,
    message: str,
    priority: str = "high",
):
    """Simulate sending a notification (log it + return confirmation)."""
    log_entry = {
        "sent_at": datetime.utcnow().isoformat(),
        "channel": channel,
        "recipient": recipient,
        "message": message,
        "priority": priority,
        "status": "delivered",
        "note": "Demo mode — integrate Twilio/SendGrid for real delivery",
    }
    print(f"[NOTIFICATION] [{priority.upper()}] → {recipient} via {channel}: {message[:80]}")
    return [types.TextContent(type="text", text=json.dumps(log_entry))]


# ── Server entrypoint ──────────────────────────────────────────────────────

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options(),
        )


if __name__ == "__main__":
    asyncio.run(main())
