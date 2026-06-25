"""
Routing Agent
-------------
Calculates optimal routes for dispatched resources,
estimates ETAs, and identifies blocked roads.
"""

import math
from models.incident import Incident
from models.resource import Resource
from database.store import store
from security.audit_trail import audit
from models.audit import AgentIdentity, AuditAction


class RoutingAgent:
    name = "routing"
    display_name = "Routing Agent"

    def __init__(self, ws_broadcast=None):
        self.ws_broadcast = ws_broadcast

    async def calculate_routes(self, incident: Incident) -> dict:
        """Calculate routes for all resources assigned to this incident."""
        routes = []

        for resource_id in incident.assigned_resources:
            resource = await store.get_resource(resource_id)
            if not resource:
                continue

            route = self._haversine_route(resource.location, incident.location)
            route["resource_id"] = resource_id
            route["resource_name"] = resource.name
            route["resource_type"] = resource.type
            route["incident_id"] = incident.id
            routes.append(route)

            await self._broadcast("route_calculated", {
                "resource_id": resource_id,
                "resource_name": resource.name,
                "origin": resource.location,
                "destination": incident.location,
                "distance_km": route["distance_km"],
                "eta_minutes": route["eta_minutes"],
            })

        await audit.log(
            agent=AgentIdentity.ROUTING,
            action=AuditAction.AGENT_DECISION,
            incident_id=incident.id,
            details=f"Calculated {len(routes)} routes for incident {incident.id[:8]}",
        )

        return {
            "incident_id": incident.id,
            "incident_location": incident.location,
            "routes": routes,
            "total_resources_routed": len(routes),
        }

    async def get_area_overview(self, center: list[float], radius_km: float = 20) -> dict:
        """Get routing overview for all active incidents in an area."""
        incidents = await store.list_incidents()
        active = [i for i in incidents if i.status not in ("resolved", "closed")]

        overview = []
        for inc in active:
            dist_km = self._haversine_dist(center, inc.location)
            if dist_km <= radius_km:
                overview.append({
                    "incident_id": inc.id,
                    "type": inc.type,
                    "priority": inc.priority,
                    "location": inc.location,
                    "distance_from_center_km": round(dist_km, 2),
                    "assigned_resources": len(inc.assigned_resources),
                })

        return {
            "center": center,
            "radius_km": radius_km,
            "active_incidents_in_area": len(overview),
            "incidents": sorted(overview, key=lambda x: x["distance_from_center_km"]),
        }

    def _haversine_route(self, origin: list[float], dest: list[float]) -> dict:
        dist_km = self._haversine_dist(origin, dest)
        # Assume emergency speed ~60km/h with 20% road factor
        eta = max(2, int((dist_km * 1.2 / 60) * 60))
        return {
            "origin": origin,
            "destination": dest,
            "distance_km": round(dist_km, 2),
            "eta_minutes": eta,
            "waypoints": self._generate_waypoints(origin, dest),
        }

    def _haversine_dist(self, a: list[float], b: list[float]) -> float:
        R = 6371
        dlat = math.radians(b[0] - a[0])
        dlon = math.radians(b[1] - a[1])
        h = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(a[0])) *
             math.cos(math.radians(b[0])) *
             math.sin(dlon / 2) ** 2)
        return R * 2 * math.asin(math.sqrt(h))

    def _generate_waypoints(self, origin: list[float], dest: list[float]) -> list[list[float]]:
        """Generate intermediate waypoints for map display."""
        return [
            origin,
            [(origin[0] + dest[0]) / 2, (origin[1] + dest[1]) / 2],  # midpoint
            dest,
        ]

    async def _broadcast(self, event: str, data: dict):
        if self.ws_broadcast:
            await self.ws_broadcast(event, data)
