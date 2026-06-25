"""
Resource Allocator Agent
------------------------
Responsible for:
 - Matching triaged incidents to available resources
 - Determining resource types needed per incident type
 - Passing dispatch actions through the HITL gate
 - Recording all dispatches in audit trail
"""

import math
from models.incident import Incident, IncidentPriority, IncidentStatus
from models.resource import Resource, ResourceType, ResourceStatus
from models.audit import AgentIdentity
from database.store import store
from security.audit_trail import audit
from security.hitl_gate import hitl_gate


# Maps incident type → required resource types (ordered by priority)
RESOURCE_REQUIREMENTS = {
    "structural_collapse": [
        ResourceType.SEARCH_RESCUE_TEAM,
        ResourceType.AMBULANCE,
        ResourceType.FIRE_TRUCK,
    ],
    "trapped_persons": [
        ResourceType.SEARCH_RESCUE_TEAM,
        ResourceType.AMBULANCE,
    ],
    "fire": [
        ResourceType.FIRE_TRUCK,
        ResourceType.AMBULANCE,
        ResourceType.HAZMAT_UNIT,
    ],
    "gas_leak": [
        ResourceType.HAZMAT_UNIT,
        ResourceType.FIRE_TRUCK,
        ResourceType.UTILITY_CREW,
    ],
    "medical_emergency": [
        ResourceType.AMBULANCE,
        ResourceType.FIELD_HOSPITAL,
    ],
    "hospital_capacity": [
        ResourceType.FIELD_HOSPITAL,
        ResourceType.AMBULANCE,
    ],
    "power_outage": [
        ResourceType.UTILITY_CREW,
    ],
    "road_blocked": [
        ResourceType.POLICE_UNIT,
        ResourceType.UTILITY_CREW,
    ],
    "seismic_event": [
        ResourceType.SEARCH_RESCUE_TEAM,
        ResourceType.AMBULANCE,
        ResourceType.FIELD_HOSPITAL,
        ResourceType.FIRE_TRUCK,
    ],
    "evacuation_needed": [
        ResourceType.POLICE_UNIT,
        ResourceType.EMERGENCY_SHELTER,
        ResourceType.WATER_SUPPLY,
    ],
    "flood": [
        ResourceType.HELICOPTER,
        ResourceType.SEARCH_RESCUE_TEAM,
        ResourceType.WATER_SUPPLY,
    ],
}

# How many units to deploy per priority
UNITS_PER_PRIORITY = {
    IncidentPriority.P1_CRITICAL: 3,
    IncidentPriority.P2_HIGH:     2,
    IncidentPriority.P3_MEDIUM:   1,
    IncidentPriority.P4_LOW:      1,
}


class ResourceAllocatorAgent:
    name = "resource_allocator"
    display_name = "Resource Allocator Agent"

    def __init__(self, ws_broadcast=None):
        self.ws_broadcast = ws_broadcast

    async def allocate(self, incident: Incident) -> dict:
        """
        Find and dispatch appropriate resources for an incident.
        Routes through HITL gate before dispatching.
        """
        required_types = RESOURCE_REQUIREMENTS.get(
            incident.type, [ResourceType.AMBULANCE, ResourceType.SEARCH_RESCUE_TEAM]
        )
        units_needed = UNITS_PER_PRIORITY.get(
            incident.priority, 1
        )

        dispatched = []
        pending_approval = []

        for resource_type in required_types:
            available = await store.get_available_resources(type=resource_type)
            if not available:
                continue

            # Sort by proximity to incident
            available.sort(key=lambda r: self._dist(r.location, incident.location))

            # Take the closest N units
            candidates = available[:units_needed]

            # Build HITL request
            resource_names = [r.name for r in candidates]
            action_type = "dispatch_resources"
            description = (
                f"Dispatch {len(candidates)}× {resource_type.replace('_', ' ').title()} "
                f"({', '.join(resource_names)}) to {incident.priority} incident "
                f"at {incident.location}"
            )
            reasoning = (
                f"Incident type '{incident.type}' requires {resource_type}. "
                f"Priority {incident.priority} → {units_needed} unit(s) recommended. "
                f"Closest available units selected."
            )

            hitl_req = await hitl_gate.request(
                requesting_agent=self.name,
                action_type=action_type,
                action_description=description,
                reasoning=reasoning,
                incident_id=incident.id,
                resource_ids=[r.id for r in candidates],
                estimated_impact=f"ETA {self._estimate_eta(candidates[0], incident)}min",
                resource_count=len(candidates),
            )

            await self._broadcast("hitl_request", {
                "hitl_id": hitl_req.id,
                "tier": hitl_req.tier,
                "action": description,
                "reasoning": reasoning,
                "incident_id": incident.id,
                "resource_count": len(candidates),
            })

            # Tier 1 — already auto-approved
            if hitl_req.resolution == "approved":
                for resource in candidates:
                    eta = self._estimate_eta(resource, incident)
                    dispatched_resource = await store.dispatch_resource(
                        resource.id, incident.id, eta
                    )
                    if dispatched_resource:
                        dispatched.append({
                            "resource_id": resource.id,
                            "resource_name": resource.name,
                            "resource_type": resource_type,
                            "incident_id": incident.id,
                            "eta_minutes": eta,
                        })
                        await audit.resource_dispatched(
                            resource.id, incident.id,
                            resource.name,
                            approved_by=hitl_req.resolved_by,
                        )
                        await self._broadcast("resource_dispatched", {
                            "resource_id": resource.id,
                            "resource_name": resource.name,
                            "resource_type": resource_type,
                            "incident_id": incident.id,
                            "origin": resource.location,
                            "destination": incident.location,
                            "eta_minutes": eta,
                        })
            else:
                # Tier 2/3 — needs human, add to pending
                pending_approval.append({
                    "hitl_id": hitl_req.id,
                    "tier": hitl_req.tier,
                    "description": description,
                    "candidates": [r.id for r in candidates],
                })

        # Update incident status
        if dispatched:
            incident.status = IncidentStatus.ASSIGNED
            incident.assigned_resources = [d["resource_id"] for d in dispatched]
            await store.save_incident(incident)

        return {
            "incident_id": incident.id,
            "dispatched": dispatched,
            "pending_approval": pending_approval,
            "total_dispatched": len(dispatched),
            "total_pending": len(pending_approval),
        }

    async def approve_and_dispatch(self, hitl_id: str, approved_by: str = "operator") -> dict:
        """Called when a human approves a Tier 2 HITL request."""
        req = await store.get_hitl_request(hitl_id)
        if not req:
            return {"error": "HITL request not found"}

        await hitl_gate.resolve(hitl_id, "approved", approved_by)

        dispatched = []
        for resource_id in req.resource_ids:
            resource = await store.get_resource(resource_id)
            if resource and resource.status == ResourceStatus.AVAILABLE:
                incident = await store.get_incident(req.incident_id) if req.incident_id else None
                eta = self._estimate_eta(resource, incident) if incident else 10
                dispatched_r = await store.dispatch_resource(resource_id, req.incident_id, eta)
                if dispatched_r:
                    dispatched.append(resource_id)
                    await audit.resource_dispatched(
                        resource_id, req.incident_id,
                        resource.name, approved_by=approved_by,
                    )
                    await self._broadcast("resource_dispatched", {
                        "resource_id": resource_id,
                        "resource_name": resource.name,
                        "incident_id": req.incident_id,
                        "origin": resource.location,
                        "destination": incident.location if incident else [],
                        "eta_minutes": eta,
                        "approved_by": approved_by,
                    })

        return {"approved": True, "dispatched_resource_ids": dispatched}

    def _dist(self, a: list[float], b: list[float]) -> float:
        return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)

    def _estimate_eta(self, resource: Resource, incident: Incident) -> int:
        dist_deg = self._dist(resource.location, incident.location)
        dist_km = dist_deg * 111  # ~111km per degree
        speed_kmh = 60
        return max(2, int((dist_km / speed_kmh) * 60))

    async def _broadcast(self, event: str, data: dict):
        if self.ws_broadcast:
            await self.ws_broadcast(event, data)
