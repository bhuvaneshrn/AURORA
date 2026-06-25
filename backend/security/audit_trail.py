"""
Immutable Audit Trail
---------------------
Every agent decision, tool call, HITL event, and signal lifecycle
step is written here. The list is append-only — nothing is ever
deleted or overwritten. In production this maps to an INSERT-only
PostgreSQL table with no UPDATE/DELETE privileges for the app user.
"""

from datetime import datetime
from typing import Optional
from models.audit import AuditEntry, AuditAction, AgentIdentity
from database.store import store


class AuditTrail:

    async def log(
        self,
        agent: AgentIdentity,
        action: AuditAction,
        details: str = "",
        incident_id: Optional[str] = None,
        resource_id: Optional[str] = None,
        signal_id: Optional[str] = None,
        payload: Optional[dict] = None,
        session_id: Optional[str] = None,
        approved_by: Optional[str] = None,
    ) -> AuditEntry:
        entry = AuditEntry(
            agent=agent,
            action=action,
            details=details,
            incident_id=incident_id,
            resource_id=resource_id,
            signal_id=signal_id,
            payload=payload,
            session_id=session_id,
            approved_by=approved_by,
        )
        await store.append_audit(entry)
        return entry

    # ── Convenience wrappers ───────────────────────────────────────────────

    async def signal_received(self, agent: AgentIdentity, signal_id: str, source: str):
        return await self.log(
            agent=agent,
            action=AuditAction.SIGNAL_RECEIVED,
            signal_id=signal_id,
            details=f"Signal received from {source}",
        )

    async def signal_verified(self, signal_id: str, credibility: float):
        return await self.log(
            agent=AgentIdentity.VERIFICATION,
            action=AuditAction.SIGNAL_VERIFIED,
            signal_id=signal_id,
            details=f"Credibility score: {credibility:.2f}",
        )

    async def signal_rejected(self, signal_id: str, reason: str):
        return await self.log(
            agent=AgentIdentity.VERIFICATION,
            action=AuditAction.SIGNAL_REJECTED,
            signal_id=signal_id,
            details=reason,
        )

    async def incident_created(self, incident_id: str, priority: str, severity: float):
        return await self.log(
            agent=AgentIdentity.TRIAGE,
            action=AuditAction.INCIDENT_CREATED,
            incident_id=incident_id,
            details=f"Priority: {priority} | Severity: {severity:.1f}",
        )

    async def resource_dispatched(
        self, resource_id: str, incident_id: str,
        resource_name: str, approved_by: Optional[str] = None
    ):
        return await self.log(
            agent=AgentIdentity.RESOURCE_ALLOCATOR,
            action=AuditAction.RESOURCE_DISPATCHED,
            resource_id=resource_id,
            incident_id=incident_id,
            details=f"Dispatched {resource_name}",
            approved_by=approved_by,
        )

    async def hitl_requested(self, req_id: str, tier: str, action: str, agent: str):
        return await self.log(
            agent=AgentIdentity(agent) if agent in AgentIdentity._value2member_map_ else AgentIdentity.SYSTEM,
            action=AuditAction.HITL_REQUESTED,
            details=f"[{tier}] {action}",
            payload={"hitl_request_id": req_id},
        )

    async def hitl_resolved(self, req_id: str, resolution: str, resolved_by: str):
        action = AuditAction.HITL_APPROVED if resolution == "approved" else AuditAction.HITL_REJECTED
        return await self.log(
            agent=AgentIdentity.HUMAN_OPERATOR,
            action=action,
            details=f"HITL {resolution} by {resolved_by}",
            payload={"hitl_request_id": req_id},
            approved_by=resolved_by,
        )

    async def agent_decision(self, agent: AgentIdentity, decision: str, incident_id: Optional[str] = None):
        return await self.log(
            agent=agent,
            action=AuditAction.AGENT_DECISION,
            details=decision,
            incident_id=incident_id,
        )

    async def notification_sent(self, channel: str, recipient: str, incident_id: Optional[str] = None):
        return await self.log(
            agent=AgentIdentity.COMMS_COORDINATOR,
            action=AuditAction.NOTIFICATION_SENT,
            incident_id=incident_id,
            details=f"Sent via {channel} to {recipient}",
        )


# Singleton
audit = AuditTrail()
