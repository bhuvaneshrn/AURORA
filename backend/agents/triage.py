"""
Triage Agent
------------
Responsible for:
 - Taking verified signals and creating structured Incident records
 - Scoring incidents by severity (signal severity + source weight + affected count)
 - Assigning priority tiers: P1_CRITICAL, P2_HIGH, P3_MEDIUM, P4_LOW
 - Clustering nearby signals into single incidents (deduplication at incident level)
"""

import math
from models.signal import CrisisSignal, SignalType
from models.incident import Incident, IncidentPriority, IncidentStatus
from database.store import store
from security.audit_trail import audit
from models.audit import AgentIdentity


# Priority thresholds
P1_THRESHOLD = 8.0
P2_THRESHOLD = 6.0
P3_THRESHOLD = 4.0

# Clustering radius (degrees, ~1km = 0.009)
CLUSTER_RADIUS_DEG = 0.015

# Signal type → base impact multiplier
TYPE_MULTIPLIERS = {
    SignalType.STRUCTURAL_COLLAPSE: 1.5,
    SignalType.TRAPPED_PERSONS:     1.4,
    SignalType.SEISMIC_EVENT:       1.3,
    SignalType.MEDICAL_EMERGENCY:   1.3,
    SignalType.FIRE:                1.2,
    SignalType.GAS_LEAK:            1.1,
    SignalType.EVACUATION_NEEDED:   1.1,
    SignalType.HOSPITAL_CAPACITY:   1.0,
    SignalType.POWER_OUTAGE:        0.8,
    SignalType.ROAD_BLOCKED:        0.7,
    SignalType.WATER_MAIN_BREAK:    0.7,
    SignalType.AFTERSHOCK:          0.6,
    SignalType.UNKNOWN:             0.5,
}


class TriageAgent:
    name = "triage"
    display_name = "Triage Agent"

    def __init__(self, ws_broadcast=None):
        self.ws_broadcast = ws_broadcast

    async def triage_signal(self, signal: CrisisSignal) -> Incident:
        """
        Convert a verified signal into a triaged Incident.
        Checks for nearby existing incidents before creating new ones.
        """
        # Check if we can merge into an existing incident
        existing_incidents = await store.list_incidents()
        nearby = self._find_nearby_incident(signal, existing_incidents)

        if nearby:
            # Update existing incident severity if this signal is worse
            if signal.severity > nearby.severity_score:
                nearby.severity_score = self._compute_severity(signal)
                nearby.priority = self._assign_priority(nearby.severity_score)
                nearby.source_signal_ids.append(signal.id)
                nearby.updated_at = __import__("datetime").datetime.utcnow()
                updated = await store.save_incident(nearby)
                await self._broadcast("incident_updated", self._incident_dict(updated))
                return updated
            else:
                nearby.source_signal_ids.append(signal.id)
                await store.save_incident(nearby)
                return nearby

        # Create new incident
        severity = self._compute_severity(signal)
        priority = self._assign_priority(severity)

        description = self._generate_description(signal)

        incident = Incident(
            type=signal.type,
            status=IncidentStatus.TRIAGED,
            priority=priority,
            location=signal.location,
            severity_score=severity,
            affected_count=signal.affected_count,
            description=description,
            source_signal_ids=[signal.id],
            triage_notes=f"Auto-triaged from {signal.source}. Credibility: {signal.credibility_score:.2f}",
        )

        saved = await store.save_incident(incident)

        await audit.incident_created(
            incident_id=saved.id,
            priority=priority,
            severity=severity,
        )

        await self._broadcast("incident_created", self._incident_dict(saved))

        return saved

    async def triage_batch(self, signals: list[CrisisSignal]) -> list[Incident]:
        """Triage multiple verified signals. Returns list of incidents created/updated."""
        incidents = []
        for signal in signals:
            if signal.verified:
                incident = await self.triage_signal(signal)
                if incident not in incidents:
                    incidents.append(incident)
        return incidents

    # ── Private helpers ─────────────────────────────────────────────────────

    def _compute_severity(self, signal: CrisisSignal) -> float:
        """
        Composite severity score (0–10):
          base_severity × type_multiplier × credibility_weight
        """
        multiplier = TYPE_MULTIPLIERS.get(signal.type, 1.0)
        credibility_weight = 0.7 + (signal.credibility_score * 0.3)  # 0.7–1.0
        score = signal.severity * multiplier * credibility_weight
        return round(min(10.0, score), 2)

    def _assign_priority(self, severity: float) -> str:
        if severity >= P1_THRESHOLD:
            return IncidentPriority.P1_CRITICAL
        elif severity >= P2_THRESHOLD:
            return IncidentPriority.P2_HIGH
        elif severity >= P3_THRESHOLD:
            return IncidentPriority.P3_MEDIUM
        return IncidentPriority.P4_LOW

    def _find_nearby_incident(
        self, signal: CrisisSignal, incidents: list[Incident]
    ) -> Incident | None:
        """Find an existing incident of the same type within cluster radius."""
        for inc in incidents:
            if inc.type != signal.type:
                continue
            if inc.status in ("resolved", "closed"):
                continue
            dist = self._dist(signal.location, inc.location)
            if dist < CLUSTER_RADIUS_DEG:
                return inc
        return None

    def _dist(self, a: list[float], b: list[float]) -> float:
        return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)

    def _generate_description(self, signal: CrisisSignal) -> str:
        type_labels = {
            "structural_collapse": "Building structural collapse reported",
            "trapped_persons": f"{signal.affected_count or 'Multiple'} persons reported trapped",
            "fire": "Fire reported — potential spread risk",
            "gas_leak": "Gas leak detected — evacuation risk",
            "road_blocked": "Road obstruction — emergency access affected",
            "power_outage": "Power outage — critical systems at risk",
            "hospital_capacity": "Hospital at or near capacity",
            "seismic_event": f"Seismic event detected — magnitude estimated {signal.severity}",
            "medical_emergency": "Mass medical emergency reported",
            "evacuation_needed": "Evacuation order may be required",
        }
        base = type_labels.get(signal.type, f"{signal.type} reported")
        return f"{base}. Source: {signal.source}. Details: {signal.details or 'No additional details'}"

    def _incident_dict(self, incident: Incident) -> dict:
        return {
            "incident_id": incident.id,
            "type": incident.type,
            "priority": incident.priority,
            "severity_score": incident.severity_score,
            "location": incident.location,
            "description": incident.description,
            "status": incident.status,
        }

    async def _broadcast(self, event: str, data: dict):
        if self.ws_broadcast:
            await self.ws_broadcast(event, data)
