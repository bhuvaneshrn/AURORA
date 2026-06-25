"""
AURORA FastAPI Application
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

from agents.crisis_commander import commander
from websocket.manager import ws_manager
from database.store import store
from models.incident import IncidentStatus

# ── Signal buffer — collects signals, processes in 3-second batches ─────────
signal_buffer: list[dict] = []
_processor_task: asyncio.Task | None = None


async def _background_processor():
    """
    Runs every 3 seconds.
    Drains the signal buffer and runs ONE pipeline call per batch.
    This prevents 26 separate pipeline runs flooding the frontend.
    """
    while True:
        await asyncio.sleep(3)
        if signal_buffer:
            batch = signal_buffer.copy()
            signal_buffer.clear()
            try:
                await commander.process_signals(batch)
            except Exception as e:
                print(f"[Processor] Error: {e}")


# ── Lifespan ────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _processor_task

    async def broadcast(event: str, data: dict):
        await ws_manager.broadcast(event, data)

    commander.set_broadcast(broadcast)
    await commander.startup()

    # Start ADK pipeline (Gemini-powered agents)
    from agents.adk_agents import adk_runner
    adk_runner.setup()

    # Start background batch processor
    _processor_task = asyncio.create_task(_background_processor())

    yield

    _processor_task.cancel()
    print("[AURORA] Shutting down...")


app = FastAPI(
    title="AURORA — Agentic Disaster Response Coordinator",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request Models ───────────────────────────────────────────────────────────

class SignalInjectRequest(BaseModel):
    signals: list[dict]

class ScenarioActivateRequest(BaseModel):
    name: str
    signals: list[dict]

class HITLResolveRequest(BaseModel):
    approved: bool
    operator: str = "operator"
    rejection_reason: Optional[str] = None

class SingleSignalRequest(BaseModel):
    signal: dict


# ── Routes ───────────────────────────────────────────────────────────────────

@app.get("/")
async def health():
    stats = await store.get_stats()
    return {
        "status": "online",
        "system": "AURORA Crisis Commander",
        "version": "1.0.0",
        "stats": stats,
    }


@app.get("/api/dashboard")
async def get_dashboard():
    return await commander.get_dashboard_state()

@app.get("/api/stats")
async def get_stats():
    return await store.get_stats()


@app.get("/api/incidents")
async def list_incidents(status: Optional[str] = None, limit: int = 100):
    st = None
    if status:
        try:
            st = IncidentStatus(status)
        except ValueError:
            raise HTTPException(400, f"Invalid status: {status}")
    incidents = await store.list_incidents(status=st, limit=limit)
    return [i.model_dump() for i in incidents]

@app.get("/api/incidents/{incident_id}")
async def get_incident(incident_id: str):
    inc = await store.get_incident(incident_id)
    if not inc:
        raise HTTPException(404, "Incident not found")
    return inc.model_dump()


@app.get("/api/resources")
async def list_resources(type: Optional[str] = None, status: Optional[str] = None):
    resources = await store.list_resources()
    if type:
        resources = [r for r in resources if r.type == type]
    if status:
        resources = [r for r in resources if r.status == status]
    return [r.model_dump() for r in resources]


@app.get("/api/audit")
async def get_audit(incident_id: Optional[str] = None, limit: int = 200):
    log = await store.get_audit_log(incident_id=incident_id, limit=limit)
    return [e.model_dump() for e in log]


@app.get("/api/hitl/pending")
async def get_pending_hitl():
    pending = await store.list_pending_hitl()
    return [h.model_dump() for h in pending]

@app.post("/api/hitl/{hitl_id}/resolve")
async def resolve_hitl(hitl_id: str, body: HITLResolveRequest):
    req = await store.get_hitl_request(hitl_id)
    if not req:
        raise HTTPException(404, "HITL request not found")
    if req.resolution:
        raise HTTPException(400, "Already resolved")
    result = await commander.handle_hitl_approval(
        hitl_id=hitl_id,
        approved=body.approved,
        operator=body.operator,
    )
    return result


@app.post("/api/signals/inject")
async def inject_signals(body: SignalInjectRequest):
    """Bulk inject — goes straight to pipeline (used for scenario activate)."""
    if not body.signals:
        raise HTTPException(400, "No signals provided")
    asyncio.create_task(commander.process_signals(body.signals))
    return {"accepted": len(body.signals), "status": "pipeline_started"}


@app.post("/api/signals/inject/single")
async def inject_single_signal(body: SingleSignalRequest):
    """
    Queue one signal into the 3-second batch buffer.
    The background processor drains this buffer and runs ONE pipeline
    per batch — so the frontend never gets hit with 26 simultaneous pipelines.
    """
    signal_buffer.append(body.signal)
    return {"accepted": 1, "status": "queued", "buffer_size": len(signal_buffer)}


@app.post("/api/scenario/activate")
async def activate_scenario(body: ScenarioActivateRequest):
    asyncio.create_task(commander.activate_scenario(body.name, body.signals))
    return {
        "status": "scenario_activated",
        "name": body.name,
        "signal_count": len(body.signals),
    }

@app.post("/api/scenario/reset")
async def reset_scenario():
    signal_buffer.clear()
    store.signals.clear()
    store.incidents.clear()
    store.resources.clear()
    store.audit_log.clear()
    store.hitl_queue.clear()

    from database.seed import seed_resources
    await seed_resources()

    commander._scenario_active = False
    commander._scenario_name = "Standby"

    await ws_manager.broadcast("scenario_reset", {"message": "AURORA reset — resources re-seeded"})
    return {"status": "reset"}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        state = await commander.get_dashboard_state()
        await ws_manager.send_to(ws, "initial_state", state)
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await ws_manager.send_to(ws, "pong", {})
    except WebSocketDisconnect:
        await ws_manager.disconnect(ws)
    except Exception as e:
        print(f"[WS] Error: {e}")
        await ws_manager.disconnect(ws)


# ── ADK Routes ───────────────────────────────────────────────────────────────

class ADKRunRequest(BaseModel):
    prompt: str
    session_id: str = "default"


@app.get("/api/adk/status")
async def adk_status():
    """Get ADK pipeline status and configuration."""
    from agents.adk_agents import adk_runner
    return adk_runner.get_pipeline_info()


@app.post("/api/adk/run")
async def adk_run(body: ADKRunRequest):
    """
    Run the full ADK multi-agent pipeline with a custom prompt.
    Requires GOOGLE_API_KEY to be set.
    """
    from agents.adk_agents import adk_runner
    if not adk_runner.is_ready:
        raise HTTPException(503, "ADK not ready — set GOOGLE_API_KEY in .env")
    result = await adk_runner.run(body.prompt, body.session_id)
    return {"response": result, "session_id": body.session_id}


@app.post("/api/adk/sitrep")
async def adk_sitrep():
    """Generate an AI-powered SITREP using the ADK Situation Reporter."""
    from agents.adk_agents import adk_runner
    if not adk_runner.is_ready:
        # Fallback to rule-based reporter
        from agents.support_agents import SituationReporterAgent
        reporter = SituationReporterAgent()
        cop = await reporter.generate_cop("Active Scenario")
        return {"source": "rule_based", "report": cop}

    prompt = """Generate a complete SITREP for the current disaster response operation.
    Check all active incidents, resource deployments, and system statistics.
    Provide actionable intelligence for the incident commander."""

    result = await adk_runner.run(prompt, session_id="sitrep")
    return {"source": "adk_gemini", "report": result}
