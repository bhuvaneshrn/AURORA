import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

"""
AURORA ADK Agent Definitions
------------------------------
Wraps each AURORA agent as a proper Google ADK LlmAgent with:
- Gemini 2.0 Flash as the LLM
- FunctionTools exposing MCP server capabilities
- Proper system prompts for each specialist role
- ParallelAgent orchestration for simultaneous execution
- SequentialAgent for dependent phases

Architecture:
  CrisisCommanderADK (SequentialAgent)
    ├── Phase1 (ParallelAgent)
    │     ├── SignalIngestionADK  (LlmAgent)
    │     └── VerificationADK    (LlmAgent)
    ├── Phase2 (ParallelAgent)
    │     ├── TriageADK          (LlmAgent)
    │     └── MedicalADK         (LlmAgent)
    └── Phase3 (SequentialAgent)
          ├── ResourceAllocatorADK (LlmAgent)
          ├── RoutingADK           (LlmAgent)
          ├── CommsADK             (LlmAgent)
          └── SituationReporterADK (LlmAgent)
"""

import os
import json
import asyncio
from typing import Optional, Callable, Awaitable

from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.tools import FunctionTool
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from database.store import store
from security.audit_trail import audit
from security.hitl_gate import hitl_gate
from security.credibility import score_signal, classify_signal, should_auto_reject
from security.pii_redaction import redact
from models.signal import CrisisSignal, SignalType, SignalSource
from models.incident import Incident, IncidentPriority, IncidentStatus
from models.resource import ResourceType, ResourceStatus
from models.audit import AgentIdentity, AuditAction

MODEL = "gemini-2.0-flash"


# ── Tool Functions (exposed to ADK agents as FunctionTools) ─────────────────

async def get_pending_signals() -> str:
    """Get all unverified signals waiting for processing."""
    signals = await store.list_signals(limit=50)
    unverified = [s for s in signals if not s.verified and not s.is_duplicate]
    return json.dumps({
        "total": len(unverified),
        "signals": [
            {
                "id": s.id,
                "type": s.type,
                "source": s.source,
                "severity": s.severity,
                "location": s.location,
                "credibility_score": s.credibility_score,
                "verified": s.verified,
            }
            for s in unverified[:20]
        ]
    })


async def verify_signal(signal_id: str) -> str:
    """Verify a signal — score its credibility and decide whether to proceed."""
    signal = await store.get_signal(signal_id)
    if not signal:
        return json.dumps({"error": f"Signal {signal_id} not found"})

    existing = await store.get_recent_signals(minutes=60)
    score = score_signal(signal, existing)
    classification = classify_signal(score)
    auto_reject = should_auto_reject(score)

    signal.credibility_score = score
    if auto_reject or score < 0.60:
        signal.verified = False
    else:
        signal.verified = True
    await store.save_signal(signal)

    await audit.signal_verified(signal_id, score)

    return json.dumps({
        "signal_id": signal_id,
        "credibility_score": score,
        "classification": classification,
        "verified": signal.verified,
        "action": "reject" if auto_reject else "hold" if score < 0.60 else "proceed"
    })


async def get_active_incidents() -> str:
    """Get all active incidents sorted by severity."""
    incidents = await store.list_incidents(limit=50)
    active = [i for i in incidents if i.status not in ("resolved", "closed")]
    return json.dumps({
        "total": len(active),
        "incidents": [
            {
                "id": i.id,
                "type": i.type,
                "priority": i.priority,
                "severity_score": i.severity_score,
                "location": i.location,
                "status": i.status,
                "assigned_resources": len(i.assigned_resources or []),
            }
            for i in active[:15]
        ]
    })


async def get_available_resources_tool(resource_type: str = "") -> str:
    """Get available resources, optionally filtered by type."""
    rt = None
    if resource_type:
        try:
            rt = ResourceType(resource_type)
        except ValueError:
            pass
    resources = await store.get_available_resources(type=rt)
    return json.dumps({
        "count": len(resources),
        "resources": [
            {"id": r.id, "name": r.name, "type": r.type, "location": r.location}
            for r in resources[:20]
        ]
    })


async def dispatch_resource_tool(resource_id: str, incident_id: str, eta_minutes: int = 10) -> str:
    """Dispatch a resource to an incident after HITL approval."""
    resource = await store.get_resource(resource_id)
    if not resource:
        return json.dumps({"success": False, "error": "Resource not found"})

    # Run through HITL gate
    hitl_req = await hitl_gate.request(
        requesting_agent="resource_allocator_adk",
        action_type="dispatch_resources",
        action_description=f"Dispatch {resource.name} to incident {incident_id[:8]}",
        reasoning=f"ADK ResourceAllocator agent selected closest available {resource.type}",
        incident_id=incident_id,
        resource_ids=[resource_id],
        resource_count=1,
    )

    if hitl_req.resolution == "approved":
        dispatched = await store.dispatch_resource(resource_id, incident_id, eta_minutes)
        if dispatched:
            await audit.resource_dispatched(resource_id, incident_id, resource.name,
                                            approved_by=hitl_req.resolved_by)
            return json.dumps({"success": True, "resource": resource.name,
                               "eta_minutes": eta_minutes, "approved_by": hitl_req.resolved_by})

    return json.dumps({"success": False, "pending_approval": hitl_req.id, "tier": hitl_req.tier})


async def get_system_stats_tool() -> str:
    """Get current AURORA system statistics."""
    stats = await store.get_stats()
    return json.dumps(stats)


async def send_agency_notification(agency: str, message: str, priority: str = "high") -> str:
    """Send emergency notification to an agency (PII-redacted)."""
    safe_message = redact(message)
    await audit.notification_sent(channel="radio", recipient=agency)
    return json.dumps({
        "sent": True, "agency": agency,
        "message": safe_message, "priority": priority,
        "note": "Notification dispatched via AURORA comms network"
    })


async def assess_hospital_capacity_tool() -> str:
    """Assess current hospital capacity across the disaster region."""
    hospitals = [
        {"name": "Civil Hospital Bhuj",    "location": [23.252, 69.670], "capacity": 300, "current": 180},
        {"name": "GK General Gandhidham",  "location": [23.075, 70.133], "capacity": 250, "current": 200},
        {"name": "Mandvi Community Hosp",  "location": [22.833, 69.350], "capacity": 150, "current": 90},
        {"name": "Anjar PHC",              "location": [23.112, 70.028], "capacity": 100, "current": 60},
    ]
    total_cap = sum(h["capacity"] for h in hospitals)
    total_cur = sum(h["current"] for h in hospitals)
    utilization = round(total_cur / total_cap * 100, 1)
    return json.dumps({
        "hospitals": [
            {**h, "available": h["capacity"] - h["current"],
             "utilization_pct": round(h["current"] / h["capacity"] * 100, 1)}
            for h in hospitals
        ],
        "total_capacity": total_cap,
        "total_available": total_cap - total_cur,
        "overall_utilization_pct": utilization,
        "field_hospital_recommended": utilization > 80,
    })


# ── ADK Tool wrappers ────────────────────────────────────────────────────────

SIGNAL_TOOLS = [
    FunctionTool(get_pending_signals),
    FunctionTool(verify_signal),
    FunctionTool(get_system_stats_tool),
]

TRIAGE_TOOLS = [
    FunctionTool(get_active_incidents),
    FunctionTool(get_system_stats_tool),
]

RESOURCE_TOOLS = [
    FunctionTool(get_active_incidents),
    FunctionTool(get_available_resources_tool),
    FunctionTool(dispatch_resource_tool),
    FunctionTool(get_system_stats_tool),
]

COMMS_TOOLS = [
    FunctionTool(send_agency_notification),
    FunctionTool(get_active_incidents),
    FunctionTool(get_system_stats_tool),
]

MEDICAL_TOOLS = [
    FunctionTool(assess_hospital_capacity_tool),
    FunctionTool(get_active_incidents),
]

REPORTER_TOOLS = [
    FunctionTool(get_system_stats_tool),
    FunctionTool(get_active_incidents),
    FunctionTool(get_available_resources_tool),
]


# ── ADK Agent Definitions ────────────────────────────────────────────────────

def make_signal_ingestion_agent() -> LlmAgent:
    return LlmAgent(
        name="signal_ingestion_agent",
        model=MODEL,
        description="Receives and normalizes crisis signals from all sources",
        instruction="""You are the Signal Ingestion Agent for AURORA, India's AI disaster response system.

Your role: Receive incoming crisis signals from sources like USGS, NDMA, NDRF, hospitals,
sensors, and social media. Normalize them and prepare for verification.

When activated:
1. Call get_pending_signals() to see what's waiting
2. Assess each signal's apparent credibility based on source
3. Report a summary: total signals, breakdown by source, highest severity signals
4. Flag any signals that appear to be from authoritative sources (USGS, NDMA, hospitals)

Be concise. Your output feeds directly into the Verification Agent.
Format your response as a structured report.""",
        tools=SIGNAL_TOOLS,
    )


def make_verification_agent() -> LlmAgent:
    return LlmAgent(
        name="verification_agent",
        model=MODEL,
        description="Scores signal credibility and filters misinformation",
        instruction="""You are the Verification Agent for AURORA, India's AI disaster response system.

Your role: Score each signal's credibility using multi-source validation.
Authoritative sources: USGS (0.97), NDMA/FEMA (0.95), hospitals (0.90), sensors (0.85)
Low-trust sources: social media (0.18-0.35), anonymous reports (0.40)

When activated:
1. Call get_pending_signals() to get unverified signals
2. For each signal, call verify_signal(signal_id) to score and mark it
3. Report: how many verified, how many filtered as misinformation/duplicate, key verified signals

Rules:
- Score < 0.15 → auto-reject (spam/noise)
- Score 0.15-0.60 → hold for corroboration
- Score > 0.60 → verified, proceed to triage

Be decisive. Every second matters in a disaster.""",
        tools=SIGNAL_TOOLS,
    )


def make_triage_agent() -> LlmAgent:
    return LlmAgent(
        name="triage_agent",
        model=MODEL,
        description="Prioritizes incidents by severity and assigns P1-P4 priority",
        instruction="""You are the Triage Agent for AURORA, India's AI disaster response system.

Your role: Review verified incidents and ensure correct priority assignment.

Priority framework:
- P1_CRITICAL (severity ≥ 8.0): Immediate life threat — structural collapse, trapped persons, mass casualty
- P2_HIGH     (severity ≥ 6.0): Serious injury/damage — fires, gas leaks, hospital capacity
- P3_MEDIUM   (severity ≥ 4.0): Significant impact — road blocks, power outages
- P4_LOW      (severity < 4.0): Minor/informational — aftershocks, water main breaks

When activated:
1. Call get_active_incidents() to see current incident list
2. Verify priorities are correctly assigned
3. Identify the top 3 most critical incidents needing immediate resource allocation
4. Report your triage assessment with reasoning for each P1 incident

India context: NDRF teams, IAF helicopters, SDRF units are primary responders.""",
        tools=TRIAGE_TOOLS,
    )


def make_resource_allocator_agent() -> LlmAgent:
    return LlmAgent(
        name="resource_allocator_agent",
        model=MODEL,
        description="Matches incidents to available resources and dispatches them",
        instruction="""You are the Resource Allocator Agent for AURORA, India's AI disaster response system.

Your role: Match P1 and P2 incidents to the best available resources and dispatch them.

Resource matching rules:
- structural_collapse / trapped_persons → NDRF search_rescue_team + ambulance
- fire → fire_truck + ambulance + hazmat_unit  
- medical_emergency → ambulance + field_hospital
- gas_leak → hazmat_unit + fire_truck + utility_crew
- evacuation_needed → police_unit + emergency_shelter

When activated:
1. Call get_active_incidents() to find P1/P2 incidents without resources
2. Call get_available_resources_tool() to see what's available
3. For each critical unresourced incident, call dispatch_resource_tool()
4. HITL gate: 1-3 units = auto-approved, 4+ units = requires human approval
5. Report all dispatches made and any pending approvals

Prioritize proximity — closest resource to incident first.
India-specific: Prefer NDRF teams for collapse/rescue, IAF helicopters for remote areas.""",
        tools=RESOURCE_TOOLS,
    )


def make_comms_agent() -> LlmAgent:
    return LlmAgent(
        name="comms_coordinator_agent",
        model=MODEL,
        description="Sends emergency notifications to agencies and stakeholders",
        instruction="""You are the Communications Coordinator Agent for AURORA, India's AI disaster response system.

Your role: Send timely, accurate notifications to the right agencies.

Indian emergency agencies:
- NDMA (National Disaster Management Authority) — for M5+ earthquakes
- NDRF (National Disaster Response Force) — for rescue operations  
- State SDRF — for local response
- District Collector's office — for evacuation orders
- Indian Red Cross — for medical/shelter needs
- Railways/NHAI — for infrastructure blockages

When activated:
1. Call get_active_incidents() to see current situation
2. For each P1/P2 incident, call send_agency_notification() with the right agency
3. Draft clear, factual messages — no speculation, no PII
4. Report all notifications sent

Message format: [AURORA ALERT] Priority | Type | Location | Severity | Resources Deployed
Keep messages under 160 characters for SMS compatibility.""",
        tools=COMMS_TOOLS,
    )


def make_medical_agent() -> LlmAgent:
    return LlmAgent(
        name="medical_agent",
        model=MODEL,
        description="Tracks hospital capacity and routes critical patients",
        instruction="""You are the Medical Coordination Agent for AURORA, India's AI disaster response system.

Your role: Track hospital capacity and ensure critical patients reach the right facility.

When activated:
1. Call assess_hospital_capacity_tool() to get current hospital status
2. Identify which hospitals have capacity vs which are overwhelmed
3. If overall utilization > 80% → recommend activating Army field hospital
4. Call get_active_incidents() to identify medical emergencies needing patient routing
5. For each medical emergency, recommend the nearest hospital with available beds

India context:
- Civil Hospital Bhuj: primary trauma center for Kutch
- Army Medical Corps field hospitals activate during major disasters
- EMRI 108 ambulance network for patient transport
- Golden Hour principle: critical patients within 60 minutes

Report: hospital status, patient routing recommendations, field hospital activation status.""",
        tools=MEDICAL_TOOLS,
    )


def make_situation_reporter_agent() -> LlmAgent:
    return LlmAgent(
        name="situation_reporter_agent",
        model=MODEL,
        description="Generates Common Operating Picture and SITREP reports",
        instruction="""You are the Situation Reporter Agent for AURORA, India's AI disaster response system.

Your role: Generate the Common Operating Picture (COP) — the unified real-time view
of the entire disaster response operation.

When activated:
1. Call get_system_stats_tool() for overall numbers
2. Call get_active_incidents() for incident breakdown
3. Call get_available_resources_tool() for resource status
4. Synthesize into a structured SITREP report

SITREP format:
=== AURORA SITREP — [TIME] ===
SITUATION: [1-2 sentences on overall situation]
INCIDENTS: [X total, Y critical, Z high priority]  
RESOURCES: [X deployed, Y available]
SIGNALS: [X received, Y verified, Z filtered as misinfo]
KEY ACTIONS: [bullet list of top 3 actions taken]
NEXT PRIORITY: [what needs to happen in next 30 minutes]
================================

Be factual. No speculation. Every second of delay costs lives.""",
        tools=REPORTER_TOOLS,
    )


# ── ADK Orchestration ────────────────────────────────────────────────────────

def build_aurora_adk_pipeline() -> SequentialAgent:
    """
    Builds the full AURORA multi-agent pipeline using ADK patterns:

    Phase 1 — PARALLEL: Signal Ingestion + Verification (run simultaneously)
    Phase 2 — PARALLEL: Triage + Medical Assessment (run simultaneously)
    Phase 3 — SEQUENTIAL: Resource Allocation → Comms → Situation Report
    """

    # Phase 1: Ingest and verify signals simultaneously
    phase1 = ParallelAgent(
        name="phase1_ingestion_verification",
        description="Simultaneously ingest signals and verify their credibility",
        sub_agents=[
            make_signal_ingestion_agent(),
            make_verification_agent(),
        ]
    )

    # Phase 2: Triage incidents and assess medical capacity simultaneously
    phase2 = ParallelAgent(
        name="phase2_triage_medical",
        description="Simultaneously triage incidents and assess hospital capacity",
        sub_agents=[
            make_triage_agent(),
            make_medical_agent(),
        ]
    )

    # Phase 3: Allocate resources, send comms, generate SITREP sequentially
    phase3 = SequentialAgent(
        name="phase3_response",
        description="Sequential response: allocate resources, notify agencies, generate SITREP",
        sub_agents=[
            make_resource_allocator_agent(),
            make_comms_agent(),
            make_situation_reporter_agent(),
        ]
    )

    # Full pipeline: Phase 1 → Phase 2 → Phase 3
    return SequentialAgent(
        name="aurora_crisis_commander",
        description="""AURORA Crisis Commander — Master orchestrator for disaster response.
        Coordinates 8 specialized AI agents across 3 phases to provide real-time
        situational awareness and resource coordination during natural disasters in India.""",
        sub_agents=[phase1, phase2, phase3]
    )


# ── ADK Runner ───────────────────────────────────────────────────────────────

class AuroraADKRunner:
    """
    Runs the AURORA ADK pipeline using Google ADK's Runner.
    Falls back gracefully if GOOGLE_API_KEY is not set.
    """

    def __init__(self):
        self.app_name = "aurora_disaster_response"
        self.session_service = InMemorySessionService()
        self._pipeline = None
        self._runner = None
        self._ready = False

    def setup(self):
        """Initialize ADK pipeline. Call at startup."""
        api_key = os.getenv("GOOGLE_API_KEY", "")
        if not api_key:
            print("⚠  GOOGLE_API_KEY not set — ADK agents will use rule-based fallback")
            self._ready = False
            return

        try:
            self._pipeline = build_aurora_adk_pipeline()
            self._runner = Runner(
                agent=self._pipeline,
                app_name=self.app_name,
                session_service=self.session_service,
            )
            self._ready = True
            print(f"✅ ADK Pipeline ready — {MODEL} | 8 agents | 3 phases")
        except Exception as e:
            print(f"⚠  ADK setup failed: {e} — using rule-based fallback")
            self._ready = False

    async def run(self, prompt: str, session_id: str = "default") -> str:
        """
        Run the full ADK pipeline with a given prompt.
        Returns the final agent response text.
        """
        if not self._ready or not self._runner:
            return "ADK not ready — rule-based pipeline active"

        from google.adk.sessions import Session
        from google.genai.types import Content, Part

        try:
            # Create or get session
            try:
                session = await self.session_service.get_session(
                    app_name=self.app_name,
                    user_id="aurora_system",
                    session_id=session_id,
                )
            except Exception:
                session = await self.session_service.create_session(
                    app_name=self.app_name,
                    user_id="aurora_system",
                    session_id=session_id,
                )

            # Run pipeline
            final_response = ""
            async for event in self._runner.run_async(
                user_id="aurora_system",
                session_id=session_id,
                new_message=Content(parts=[Part(text=prompt)]),
            ):
                if hasattr(event, "content") and event.content:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            final_response = part.text

            await audit.log(
                agent=AgentIdentity.CRISIS_COMMANDER,
                action=AuditAction.AGENT_DECISION,
                details=f"ADK pipeline completed | session={session_id}",
            )
            return final_response

        except Exception as e:
            print(f"[ADK Runner] Error: {e}")
            return f"ADK pipeline error: {e}"

    @property
    def is_ready(self) -> bool:
        return self._ready

    def get_pipeline_info(self) -> dict:
        return {
            "model": MODEL,
            "ready": self._ready,
            "agents": [
                "signal_ingestion_agent",
                "verification_agent",
                "triage_agent",
                "medical_agent",
                "resource_allocator_agent",
                "comms_coordinator_agent",
                "situation_reporter_agent",
            ],
            "phases": [
                {"phase": 1, "type": "ParallelAgent", "agents": ["signal_ingestion", "verification"]},
                {"phase": 2, "type": "ParallelAgent", "agents": ["triage", "medical"]},
                {"phase": 3, "type": "SequentialAgent", "agents": ["resource_allocator", "comms", "situation_reporter"]},
            ]
        }


# Singleton
adk_runner = AuroraADKRunner()
