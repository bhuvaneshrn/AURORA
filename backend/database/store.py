"""
AURORA In-Memory Store
----------------------
Acts as the single source of truth during a session.
For production, swap each method body with async PostgreSQL (asyncpg) calls.
All collections are plain dicts keyed by ID for O(1) lookup.
"""

from datetime import datetime
from typing import Optional
import asyncio

from models.signal import CrisisSignal
from models.incident import Incident, IncidentStatus
from models.resource import Resource, ResourceType, ResourceStatus
from models.audit import AuditEntry
from models.agent import HITLRequest


class AuroraStore:
    def __init__(self):
        self.signals:   dict[str, CrisisSignal] = {}
        self.incidents: dict[str, Incident]     = {}
        self.resources: dict[str, Resource]     = {}
        self.audit_log: list[AuditEntry]        = []   # append-only
        self.hitl_queue: dict[str, HITLRequest] = {}
        self._lock = asyncio.Lock()

    # ── Signals ────────────────────────────────────────────────────────────

    async def save_signal(self, signal: CrisisSignal) -> CrisisSignal:
        async with self._lock:
            self.signals[signal.id] = signal
        return signal

    async def get_signal(self, signal_id: str) -> Optional[CrisisSignal]:
        return self.signals.get(signal_id)

    async def list_signals(self, limit: int = 100) -> list[CrisisSignal]:
        return list(self.signals.values())[-limit:]

    async def get_recent_signals(self, minutes: int = 30) -> list[CrisisSignal]:
        cutoff = datetime.utcnow().timestamp() - (minutes * 60)
        return [
            s for s in self.signals.values()
            if s.timestamp.timestamp() > cutoff
        ]

    # ── Incidents ──────────────────────────────────────────────────────────

    async def save_incident(self, incident: Incident) -> Incident:
        async with self._lock:
            incident.updated_at = datetime.utcnow()
            self.incidents[incident.id] = incident
        return incident

    async def get_incident(self, incident_id: str) -> Optional[Incident]:
        return self.incidents.get(incident_id)

    async def list_incidents(
        self,
        status: Optional[IncidentStatus] = None,
        limit: int = 200
    ) -> list[Incident]:
        incidents = list(self.incidents.values())
        if status:
            incidents = [i for i in incidents if i.status == status]
        return sorted(incidents, key=lambda i: i.severity_score, reverse=True)[:limit]

    async def update_incident_status(
        self, incident_id: str, status: IncidentStatus
    ) -> Optional[Incident]:
        async with self._lock:
            inc = self.incidents.get(incident_id)
            if inc:
                inc.status = status
                inc.updated_at = datetime.utcnow()
                if status == IncidentStatus.RESOLVED:
                    inc.resolved_at = datetime.utcnow()
        return inc

    # ── Resources ──────────────────────────────────────────────────────────

    async def save_resource(self, resource: Resource) -> Resource:
        async with self._lock:
            resource.last_updated = datetime.utcnow()
            self.resources[resource.id] = resource
        return resource

    async def get_resource(self, resource_id: str) -> Optional[Resource]:
        return self.resources.get(resource_id)

    async def list_resources(
        self,
        type: Optional[ResourceType] = None,
        status: Optional[ResourceStatus] = None,
    ) -> list[Resource]:
        resources = list(self.resources.values())
        if type:
            resources = [r for r in resources if r.type == type]
        if status:
            resources = [r for r in resources if r.status == status]
        return resources

    async def get_available_resources(self, type: Optional[ResourceType] = None) -> list[Resource]:
        return await self.list_resources(type=type, status=ResourceStatus.AVAILABLE)

    async def dispatch_resource(
        self, resource_id: str, incident_id: str, eta_minutes: int = 10
    ) -> Optional[Resource]:
        async with self._lock:
            res = self.resources.get(resource_id)
            if res and res.status == ResourceStatus.AVAILABLE:
                res.status = ResourceStatus.DISPATCHED
                res.current_incident_id = incident_id
                res.eta_minutes = eta_minutes
                res.last_updated = datetime.utcnow()
                return res
        return None  # not found or not available

    # ── Audit Log (append-only) ────────────────────────────────────────────

    async def append_audit(self, entry: AuditEntry) -> AuditEntry:
        async with self._lock:
            self.audit_log.append(entry)
        return entry

    async def get_audit_log(
        self,
        incident_id: Optional[str] = None,
        limit: int = 500
    ) -> list[AuditEntry]:
        log = self.audit_log
        if incident_id:
            log = [e for e in log if e.incident_id == incident_id]
        return log[-limit:]

    # ── HITL Queue ─────────────────────────────────────────────────────────

    async def add_hitl_request(self, req: HITLRequest) -> HITLRequest:
        async with self._lock:
            self.hitl_queue[req.id] = req
        return req

    async def get_hitl_request(self, req_id: str) -> Optional[HITLRequest]:
        return self.hitl_queue.get(req_id)

    async def list_pending_hitl(self) -> list[HITLRequest]:
        return [r for r in self.hitl_queue.values() if r.resolution is None]

    async def resolve_hitl(
        self,
        req_id: str,
        resolution: str,
        resolved_by: str,
        rejection_reason: Optional[str] = None,
    ) -> Optional[HITLRequest]:
        async with self._lock:
            req = self.hitl_queue.get(req_id)
            if req:
                req.resolution = resolution
                req.resolved_by = resolved_by
                req.resolved_at = datetime.utcnow()
                req.rejection_reason = rejection_reason
        return req

    # ── Stats (for dashboard) ──────────────────────────────────────────────

    async def get_stats(self) -> dict:
        incidents = list(self.incidents.values())
        resources = list(self.resources.values())
        return {
            "total_signals": len(self.signals),
            "verified_signals": sum(1 for s in self.signals.values() if s.verified),
            "filtered_signals": sum(1 for s in self.signals.values() if s.is_duplicate),
            "total_incidents": len(incidents),
            "active_incidents": sum(1 for i in incidents if i.status not in ("resolved", "closed")),
            "critical_incidents": sum(1 for i in incidents if i.priority == "P1_CRITICAL"),
            "total_resources": len(resources),
            "available_resources": sum(1 for r in resources if r.status == "available"),
            "dispatched_resources": sum(1 for r in resources if r.status == "dispatched"),
            "pending_hitl": len(await self.list_pending_hitl()),
            "audit_entries": len(self.audit_log),
        }


# Singleton — imported by all agents and routes
store = AuroraStore()
