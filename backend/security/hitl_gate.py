"""
Human-in-the-Loop (HITL) Gate
-------------------------------
Tier classification:

  Tier 1 — AUTO EXECUTE (no human needed):
    • send_alert, update_status, create_incident, log, notify
    • dispatch_resources with 1–3 units

  Tier 2 — HUMAN APPROVAL REQUIRED:
    • dispatch_resources with 4–7 units
    • activate_field_hospital
    • issue_evacuation_order
    • declare_mass_casualty

  Tier 3 — ESCALATE TO SENIOR OFFICER:
    • dispatch_resources with 8+ units
    • deploy_all_reserves
    • request_military_assistance
    • citywide_lockdown
"""

import asyncio
from datetime import datetime
from typing import Optional, Callable, Awaitable
from models.agent import HITLRequest, HITLTier
from database.store import store
from security.audit_trail import audit


TIER1_ACTIONS = {
    "send_alert", "update_status", "create_incident",
    "log_report", "notify_team", "update_resource_status",
}

TIER2_ACTIONS = {
    "activate_field_hospital",
    "issue_evacuation_order",
    "declare_mass_casualty",
    "reroute_ambulances",
}

TIER3_ACTIONS = {
    "deploy_all_reserves", "request_military_assistance",
    "citywide_lockdown", "national_emergency_declaration",
}

_hitl_listeners: list[Callable[[HITLRequest], Awaitable[None]]] = []


def register_hitl_listener(callback: Callable[[HITLRequest], Awaitable[None]]):
    _hitl_listeners.append(callback)


def classify_action(action_type: str, resource_count: int = 1) -> HITLTier:
    """
    dispatch_resources:  1-3 units → TIER1, 4-7 → TIER2, 8+ → TIER3
    Everything else keyed by action name sets above.
    """
    if action_type in TIER3_ACTIONS:
        return HITLTier.TIER3_ESCALATE

    if action_type == "dispatch_resources":
        if resource_count >= 8:
            return HITLTier.TIER3_ESCALATE
        elif resource_count >= 4:
            return HITLTier.TIER2_APPROVE
        else:
            return HITLTier.TIER1_AUTO   # 1–3 units auto

    if action_type in TIER2_ACTIONS:
        return HITLTier.TIER2_APPROVE

    if action_type in TIER1_ACTIONS:
        return HITLTier.TIER1_AUTO

    return HITLTier.TIER2_APPROVE


class HITLGate:

    async def request(
        self,
        requesting_agent: str,
        action_type: str,
        action_description: str,
        reasoning: str,
        incident_id: Optional[str] = None,
        resource_ids: Optional[list[str]] = None,
        estimated_impact: Optional[str] = None,
        resource_count: int = 1,
    ) -> HITLRequest:
        tier = classify_action(action_type, resource_count)

        req = HITLRequest(
            tier=tier,
            requesting_agent=requesting_agent,
            action_type=action_type,
            action_description=action_description,
            reasoning=reasoning,
            incident_id=incident_id,
            resource_ids=resource_ids or [],
            estimated_impact=estimated_impact,
            urgency_seconds=120 if tier == HITLTier.TIER2_APPROVE else None,
        )

        await store.add_hitl_request(req)
        await audit.hitl_requested(req.id, tier, action_type, requesting_agent)

        # Tier 1: auto-approve immediately
        if tier == HITLTier.TIER1_AUTO:
            await self.resolve(req.id, "approved", "system_auto")
            req = await store.get_hitl_request(req.id)
        else:
            # Push to UI listeners for Tier 2/3
            for listener in _hitl_listeners:
                try:
                    await listener(req)
                except Exception:
                    pass

        return req

    async def resolve(
        self,
        req_id: str,
        resolution: str,
        resolved_by: str,
        rejection_reason: Optional[str] = None,
    ) -> Optional[HITLRequest]:
        req = await store.resolve_hitl(req_id, resolution, resolved_by, rejection_reason)
        if req:
            await audit.hitl_resolved(req_id, resolution, resolved_by)
        return req

    async def wait_for_resolution(
        self,
        req_id: str,
        timeout_seconds: int = 120,
        poll_interval: float = 0.5,
    ) -> str:
        elapsed = 0.0
        while elapsed < timeout_seconds:
            req = await store.get_hitl_request(req_id)
            if req and req.resolution:
                return req.resolution
            await asyncio.sleep(poll_interval)
            elapsed += poll_interval
        return "timeout"


hitl_gate = HITLGate()
