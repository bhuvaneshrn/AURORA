"""
AURORA Backend Test Suite — 22 tests covering all critical paths
Run: cd backend && python -m pytest tests/test_aurora.py -v
"""
import asyncio
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

@pytest.fixture(autouse=True)
def fresh_store():
    from database.store import store
    store.signals.clear(); store.incidents.clear()
    store.resources.clear(); store.audit_log.clear(); store.hitl_queue.clear()
    yield store

def test_crisis_signal_schema():
    from models.signal import CrisisSignal, SignalType, SignalSource
    sig = CrisisSignal(type=SignalType.SEISMIC_EVENT, source=SignalSource.USGS_API, severity=8, location=[23.25, 70.05])
    assert sig.severity == 8 and sig.verified is False

def test_incident_schema():
    from models.incident import Incident, IncidentStatus
    inc = Incident(type="fire", location=[23.25, 70.05], severity_score=7.5, description="Test")
    assert inc.status == IncidentStatus.REPORTED and inc.assigned_resources == []

def test_resource_schema():
    from models.resource import Resource, ResourceType, ResourceStatus
    res = Resource(type=ResourceType.AMBULANCE, name="AMB-01", location=[23.25, 70.05])
    assert res.status == ResourceStatus.AVAILABLE

def test_credibility_usgs_high():
    from models.signal import CrisisSignal, SignalType, SignalSource
    from security.credibility import score_signal, classify_signal
    sig = CrisisSignal(type=SignalType.SEISMIC_EVENT, source=SignalSource.USGS_API, severity=9, location=[23.25, 70.05])
    score = score_signal(sig, [])
    assert score >= 0.90 and classify_signal(score) == "HIGH_CONFIDENCE"

def test_credibility_social_media_low():
    from models.signal import CrisisSignal, SignalType, SignalSource
    from security.credibility import score_signal, classify_signal
    sig = CrisisSignal(type=SignalType.FIRE, source=SignalSource.SOCIAL_MEDIA, severity=10, location=[23.25, 70.05])
    score = score_signal(sig, [])
    assert score < 0.45 and classify_signal(score) in ("LOW_CONFIDENCE", "UNVERIFIED")

def test_credibility_corroboration_boost():
    from models.signal import CrisisSignal, SignalType, SignalSource
    from security.credibility import score_signal
    sig1 = CrisisSignal(type=SignalType.FIRE, source=SignalSource.EMERGENCY_CALL, severity=7, location=[23.25, 70.05])
    sig2 = CrisisSignal(type=SignalType.FIRE, source=SignalSource.SENSOR_NETWORK, severity=7, location=[23.251, 70.051], verified=True)
    assert score_signal(sig1, [sig2]) > score_signal(sig1, [])

def test_duplicate_detection():
    from models.signal import CrisisSignal, SignalType, SignalSource
    from security.credibility import score_signal
    from datetime import datetime, timedelta
    sig1 = CrisisSignal(type=SignalType.FIRE, source=SignalSource.SOCIAL_MEDIA, severity=6, location=[23.25, 70.05])
    sig1.timestamp = datetime.utcnow() - timedelta(minutes=2)
    sig2 = CrisisSignal(type=SignalType.FIRE, source=SignalSource.SOCIAL_MEDIA, severity=6, location=[23.2501, 70.0501])
    score_signal(sig2, [sig1])
    assert sig2.is_duplicate is True

def test_pii_redaction_phone():
    from security.pii_redaction import redact
    result = redact("Call 555-123-4567 for help")
    assert "555-123-4567" not in result and "[PHONE REDACTED]" in result

def test_pii_redaction_email():
    from security.pii_redaction import redact
    result = redact("Contact admin@ndma.gov immediately")
    assert "admin@ndma.gov" not in result and "[EMAIL REDACTED]" in result

def test_pii_no_false_positives():
    from security.pii_redaction import redact
    text = "Deploy 3 ambulances to grid 23.25N"
    assert redact(text) == text

@pytest.mark.asyncio
async def test_hitl_tier1_auto_approved():
    from security.hitl_gate import hitl_gate
    req = await hitl_gate.request("resource_allocator", "dispatch_resources", "Dispatch 2 ambulances", "P1 incident", resource_count=2)
    assert req.tier == "tier1_auto" and req.resolution == "approved"

@pytest.mark.asyncio
async def test_hitl_tier2_pending():
    from security.hitl_gate import hitl_gate
    req = await hitl_gate.request("resource_allocator", "dispatch_resources", "Dispatch 5 units", "Mass casualty", resource_count=5)
    assert req.tier == "tier2_approve" and req.resolution is None

@pytest.mark.asyncio
async def test_hitl_tier3_escalate():
    from security.hitl_gate import hitl_gate
    req = await hitl_gate.request("crisis_commander", "deploy_all_reserves", "Deploy everything", "Catastrophic", resource_count=1)
    assert req.tier == "tier3_escalate"

@pytest.mark.asyncio
async def test_signal_ingestion():
    from agents.signal_ingestion import SignalIngestionAgent
    from database.store import store
    agent = SignalIngestionAgent()
    sig = await agent.process_signal({"type":"seismic_event","source":"usgs_api","severity":9,"location":[23.25,70.05],"credibility_score":0.97})
    assert sig is not None and len(store.signals) == 1

@pytest.mark.asyncio
async def test_verification_passes_authoritative():
    from agents.signal_ingestion import SignalIngestionAgent
    from agents.verification import VerificationAgent
    ingest, verify = SignalIngestionAgent(), VerificationAgent()
    sig = await ingest.process_signal({"type":"seismic_event","source":"usgs_api","severity":9,"location":[23.25,70.05],"credibility_score":0.97})
    verdict = await verify.verify(sig)
    assert verdict["action"] == "proceed"

@pytest.mark.asyncio
async def test_verification_filters_misinfo():
    from agents.signal_ingestion import SignalIngestionAgent
    from agents.verification import VerificationAgent
    ingest, verify = SignalIngestionAgent(), VerificationAgent()
    sig = await ingest.process_signal({"type":"fire","source":"social_media","severity":10,"location":[23.25,70.05],"credibility_score":0.12})
    verdict = await verify.verify(sig)
    assert verdict["action"] in ("reject", "hold_for_corroboration")

@pytest.mark.asyncio
async def test_triage_creates_p1_incident():
    from agents.signal_ingestion import SignalIngestionAgent
    from agents.triage import TriageAgent
    from models.incident import IncidentPriority
    ingest, triage = SignalIngestionAgent(), TriageAgent()
    sig = await ingest.process_signal({"type":"structural_collapse","source":"sensor_network","severity":9,"location":[23.25,70.05],"credibility_score":0.85})
    sig.verified = True
    incident = await triage.triage_signal(sig)
    assert incident.priority == IncidentPriority.P1_CRITICAL

@pytest.mark.asyncio
async def test_full_pipeline_dispatches_resources():
    from database.seed import seed_resources
    from agents.crisis_commander import commander
    from database.store import store
    await seed_resources()
    signals = [
        {"type":"seismic_event","source":"usgs_api","severity":9,"location":[23.25,70.05],"credibility_score":0.97,"verified":True},
        {"type":"structural_collapse","source":"sensor_network","severity":8,"location":[23.26,70.06],"credibility_score":0.85},
    ]
    result = await commander.process_signals(signals)
    assert result["signals_ingested"] == 2
    assert result["incidents_created"] >= 1
    assert result["resources_dispatched"] >= 1
    assert result["notifications_sent"] >= 1
    assert len(await store.get_audit_log()) > 5

@pytest.mark.asyncio
async def test_medical_capacity():
    from agents.support_agents import MedicalAgent
    assessment = await MedicalAgent().assess_capacity()
    assert "hospitals" in assessment and assessment["total_capacity"] > 0

@pytest.mark.asyncio
async def test_situation_reporter():
    from database.seed import seed_resources
    from agents.support_agents import SituationReporterAgent
    await seed_resources()
    cop = await SituationReporterAgent().generate_cop("Test")
    assert cop["report_number"] == 1 and "signal_stats" in cop

@pytest.mark.asyncio
async def test_store_dispatch_guard():
    from database.store import store
    from models.resource import Resource, ResourceType, ResourceStatus
    res = Resource(type=ResourceType.AMBULANCE, name="TEST-01", location=[23.25, 70.05])
    await store.save_resource(res)
    dispatched = await store.dispatch_resource(res.id, "incident-123", 10)
    assert dispatched is not None and dispatched.status == ResourceStatus.DISPATCHED
    result = await store.dispatch_resource(res.id, "incident-456", 5)
    assert result is None

@pytest.mark.asyncio
async def test_adk_pipeline_builds():
    from agents.adk_agents import build_aurora_adk_pipeline, adk_runner
    pipeline = build_aurora_adk_pipeline()
    assert pipeline.name == "aurora_crisis_commander"
    assert len(pipeline.sub_agents) == 3
    info = adk_runner.get_pipeline_info()
    assert len(info["agents"]) == 7
    assert len(info["phases"]) == 3
