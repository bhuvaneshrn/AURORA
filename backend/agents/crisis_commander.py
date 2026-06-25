"""
Crisis Commander — Master Orchestrator
---------------------------------------
Coordinates all AURORA agents in response to disaster events.

Pipeline per incoming signal batch:
  Phase 1 (Parallel):  Ingestion → Verification
  Phase 2 (Parallel):  Triage + Medical Assessment
  Phase 3 (Sequential): Resource Allocation → Routing → Comms
  Phase 4 (Async):     Situation Report generation

All phases are logged to the immutable audit trail.
"""

import asyncio
from datetime import datetime
from typing import Callable, Awaitable, Optional

from agents.signal_ingestion import SignalIngestionAgent
from agents.verification import VerificationAgent
from agents.triage import TriageAgent
from agents.resource_allocator import ResourceAllocatorAgent
from agents.routing import RoutingAgent
from agents.support_agents import CommsCoordinatorAgent, MedicalAgent, SituationReporterAgent

from database.store import store
from database.seed import seed_resources
from security.audit_trail import audit
from security.hitl_gate import register_hitl_listener
from models.audit import AgentIdentity, AuditAction
from models.agent import HITLRequest
from models.incident import IncidentPriority


class CrisisCommander:
    """
    The orchestrator. Holds references to all agents,
    drives the processing pipeline, and maintains session state.
    """

    def __init__(self):
        self._ws_broadcast: Optional[Callable] = None
        self._session_id: str = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
        self._scenario_active: bool = False
        self._scenario_name: str = "Standby"

        # Agent roster — all share the same broadcast channel
        self.signal_agent     = SignalIngestionAgent()
        self.verify_agent     = VerificationAgent()
        self.triage_agent     = TriageAgent()
        self.allocator_agent  = ResourceAllocatorAgent()
        self.routing_agent    = RoutingAgent()
        self.comms_agent      = CommsCoordinatorAgent()
        self.medical_agent    = MedicalAgent()
        self.reporter_agent   = SituationReporterAgent()

        self._agents = [
            self.signal_agent, self.verify_agent, self.triage_agent,
            self.allocator_agent, self.routing_agent, self.comms_agent,
            self.medical_agent, self.reporter_agent,
        ]

        # Register HITL listener so approvals flow back through commander
        register_hitl_listener(self._on_hitl_request)

    # ── Initialisation ──────────────────────────────────────────────────────

    async def startup(self):
        """Call once at app startup."""
        await seed_resources()
        await audit.log(
            agent=AgentIdentity.SYSTEM,
            action=AuditAction.REPORT_GENERATED,
            details=f"AURORA Crisis Commander online | session={self._session_id}",
            session_id=self._session_id,
        )
        await self._broadcast("system_ready", {
            "session_id": self._session_id,
            "message": "AURORA Crisis Commander online — all agents standing by",
            "agents": [a.display_name for a in self._agents],
        })

    def set_broadcast(self, fn: Callable[[str, dict], Awaitable[None]]):
        """Register the WebSocket broadcast function."""
        self._ws_broadcast = fn
        for agent in self._agents:
            agent.ws_broadcast = fn

    # ── Main pipeline ───────────────────────────────────────────────────────

    async def process_signals(self, raw_signals: list[dict]) -> dict:
        """
        Full pipeline: ingest → verify → triage → allocate → route → comms → report
        """
        if not raw_signals:
            return {"error": "No signals provided"}

        await self._broadcast("pipeline_started", {
            "signal_count": len(raw_signals),
            "session_id": self._session_id,
            "timestamp": datetime.utcnow().isoformat(),
        })

        await audit.log(
            agent=AgentIdentity.CRISIS_COMMANDER,
            action=AuditAction.AGENT_DECISION,
            details=f"Pipeline started: {len(raw_signals)} signals",
            session_id=self._session_id,
        )

        # ── Phase 1: Ingestion (parallel batch) ───────────────────────────
        await self._broadcast("agent_status", {"agent": "signal_ingestion", "status": "running"})
        ingested = await self.signal_agent.ingest_batch(raw_signals)
        await self._broadcast("agent_status", {"agent": "signal_ingestion", "status": "completed",
                                                "count": len(ingested)})

        # ── Phase 2: Verification (parallel) ──────────────────────────────
        await self._broadcast("agent_status", {"agent": "verification", "status": "running"})
        verify_result = await self.verify_agent.verify_batch(ingested)
        await self._broadcast("agent_status", {"agent": "verification", "status": "completed",
                                                **verify_result})

        # Only triage verified signals
        verified_signals = [
            await store.get_signal(sid)
            for sid in verify_result.get("verified_signal_ids", [])
        ]
        verified_signals = [s for s in verified_signals if s is not None]

        if not verified_signals:
            await self._broadcast("pipeline_note", {
                "message": "No signals passed verification — pipeline halted",
            })
            return {"ingested": len(ingested), "verified": 0, "incidents": []}

        # ── Phase 3: Triage + Medical (parallel) ──────────────────────────
        await self._broadcast("agent_status", {"agent": "triage", "status": "running"})
        await self._broadcast("agent_status", {"agent": "medical", "status": "running"})

        triage_task  = asyncio.create_task(self.triage_agent.triage_batch(verified_signals))
        medical_task = asyncio.create_task(self.medical_agent.assess_capacity())

        incidents, medical_assessment = await asyncio.gather(triage_task, medical_task)

        await self._broadcast("agent_status", {"agent": "triage", "status": "completed",
                                                "incidents_created": len(incidents)})
        await self._broadcast("agent_status", {"agent": "medical", "status": "completed",
                                                "field_hospital_needed": medical_assessment.get("field_hospital_recommended")})

        # ── Phase 4: Resource Allocation (sequential per incident) ─────────
        await self._broadcast("agent_status", {"agent": "resource_allocator", "status": "running"})
        allocation_results = []
        # Prioritise critical incidents first
        sorted_incidents = sorted(
            incidents,
            key=lambda i: {"P1_CRITICAL": 0, "P2_HIGH": 1, "P3_MEDIUM": 2, "P4_LOW": 3}.get(
                i.priority or "P4_LOW", 4
            )
        )
        for incident in sorted_incidents:
            result = await self.allocator_agent.allocate(incident)
            allocation_results.append(result)
        await self._broadcast("agent_status", {"agent": "resource_allocator", "status": "completed"})

        # ── Phase 5: Routing (parallel per incident) ──────────────────────
        await self._broadcast("agent_status", {"agent": "routing", "status": "running"})
        routing_tasks = [
            self.routing_agent.calculate_routes(inc)
            for inc in incidents
            if inc.assigned_resources
        ]
        routing_results = await asyncio.gather(*routing_tasks)
        await self._broadcast("agent_status", {"agent": "routing", "status": "completed",
                                                "routes_calculated": len(routing_results)})

        # ── Phase 6: Comms (parallel per incident) ─────────────────────────
        await self._broadcast("agent_status", {"agent": "comms_coordinator", "status": "running"})
        comms_tasks = [self.comms_agent.notify_incident(inc) for inc in incidents]
        comms_results = await asyncio.gather(*comms_tasks)
        total_notifications = sum(len(r) for r in comms_results)
        await self._broadcast("agent_status", {"agent": "comms_coordinator", "status": "completed",
                                                "notifications_sent": total_notifications})

        # ── Phase 7: Situation Report ──────────────────────────────────────
        await self._broadcast("agent_status", {"agent": "situation_reporter", "status": "running"})
        cop = await self.reporter_agent.generate_cop(self._scenario_name)
        await self._broadcast("agent_status", {"agent": "situation_reporter", "status": "completed"})

        summary = {
            "session_id": self._session_id,
            "signals_ingested":      len(ingested),
            "signals_verified":      len(verified_signals),
            "signals_filtered":      len(ingested) - len(verified_signals),
            "incidents_created":     len(incidents),
            "resources_dispatched":  sum(r.get("total_dispatched", 0) for r in allocation_results),
            "pending_approvals":     sum(r.get("total_pending", 0) for r in allocation_results),
            "notifications_sent":    total_notifications,
            "field_hospital_needed": medical_assessment.get("field_hospital_recommended"),
            "cop_report_number":     cop["report_number"],
        }

        await self._broadcast("pipeline_completed", summary)
        await audit.log(
            agent=AgentIdentity.CRISIS_COMMANDER,
            action=AuditAction.REPORT_GENERATED,
            details=f"Pipeline complete: {len(incidents)} incidents | {summary['resources_dispatched']} dispatched",
            session_id=self._session_id,
        )

        return summary

    async def activate_scenario(self, name: str, signals: list[dict]) -> dict:
        """Activate a named disaster scenario and start the pipeline."""
        self._scenario_active = True
        self._scenario_name = name

        await self._broadcast("scenario_activated", {
            "name": name,
            "signal_count": len(signals),
            "timestamp": datetime.utcnow().isoformat(),
        })

        result = await self.process_signals(signals)
        return result

    async def handle_hitl_approval(self, hitl_id: str, approved: bool, operator: str = "operator") -> dict:
        """Process a human approval/rejection from the UI."""
        resolution = "approved" if approved else "rejected"
        if approved:
            result = await self.allocator_agent.approve_and_dispatch(hitl_id, approved_by=operator)
        else:
            await store.resolve_hitl(hitl_id, "rejected", operator)
            result = {"rejected": True, "hitl_id": hitl_id}

        await self._broadcast("hitl_resolved", {
            "hitl_id": hitl_id,
            "resolution": resolution,
            "operator": operator,
        })
        return result

    async def get_dashboard_state(self) -> dict:
        """Return full dashboard state for initial page load."""
        stats     = await store.get_stats()
        incidents = await store.list_incidents(limit=50)
        resources = await store.list_resources()
        audit_log = await store.get_audit_log(limit=100)
        hitl      = await store.list_pending_hitl()

        return {
            "stats":     stats,
            "incidents": [i.model_dump() for i in incidents],
            "resources": [r.model_dump() for r in resources],
            "audit_log": [e.model_dump() for e in audit_log],
            "pending_hitl": [h.model_dump() for h in hitl],
            "scenario": self._scenario_name,
            "scenario_active": self._scenario_active,
            "session_id": self._session_id,
        }

    # ── Internal helpers ────────────────────────────────────────────────────

    async def _on_hitl_request(self, req: HITLRequest):
        """Called when Tier 2/3 HITL request is created — push to UI."""
        await self._broadcast("hitl_request", req.model_dump())

    async def _broadcast(self, event: str, data: dict):
        if self._ws_broadcast:
            try:
                await self._ws_broadcast(event, data)
            except Exception as e:
                print(f"[Commander] Broadcast error: {e}")


# Singleton — imported by FastAPI
commander = CrisisCommander()
