"""
Comms Coordinator Agent
-----------------------
Drafts and sends emergency notifications to agencies,
field teams, and stakeholders. Logs every communication.
"""

from datetime import datetime
from models.incident import Incident, IncidentPriority
from database.store import store
from security.audit_trail import audit
from security.pii_redaction import redact
from models.audit import AgentIdentity, AuditAction


AGENCY_CONTACTS = {
    "AFAD":         {"channel": "radio",     "recipient": "AFAD Command Center"},
    "RedCrescent":  {"channel": "email",     "recipient": "ops@kizilay.org.tr"},
    "Hospital":     {"channel": "dashboard", "recipient": "Hospital Network"},
    "Police":       {"channel": "radio",     "recipient": "Police Dispatch"},
    "FireDept":     {"channel": "radio",     "recipient": "Fire Department HQ"},
    "MediaRelease": {"channel": "email",     "recipient": "Public Affairs Office"},
}


class CommsCoordinatorAgent:
    name = "comms_coordinator"
    display_name = "Comms Coordinator Agent"

    def __init__(self, ws_broadcast=None):
        self.ws_broadcast = ws_broadcast
        self.notifications_sent: list[dict] = []

    async def notify_incident(self, incident: Incident) -> list[dict]:
        """Send appropriate notifications for a new/updated incident."""
        sent = []
        agencies = self._select_agencies(incident)

        for agency_key in agencies:
            contact = AGENCY_CONTACTS.get(agency_key, {})
            message = self._draft_message(incident, agency_key)
            message = redact(message)  # PII redaction before sending

            notification = {
                "sent_at": datetime.utcnow().isoformat(),
                "agency": agency_key,
                "channel": contact.get("channel", "dashboard"),
                "recipient": contact.get("recipient", agency_key),
                "message": message,
                "priority": "critical" if incident.priority == IncidentPriority.P1_CRITICAL else "high",
                "incident_id": incident.id,
                "status": "delivered",
            }

            self.notifications_sent.append(notification)
            await store.append_audit(__import__("models.audit", fromlist=["AuditEntry"]).AuditEntry(
                agent=AgentIdentity.COMMS_COORDINATOR,
                action=AuditAction.NOTIFICATION_SENT,
                incident_id=incident.id,
                details=f"Notified {agency_key} via {contact.get('channel')}",
            ))

            await self._broadcast("notification_sent", notification)
            sent.append(notification)

        return sent

    async def broadcast_situation_update(self, report: dict) -> dict:
        """Broadcast a situation report to all agencies."""
        notification = {
            "sent_at": datetime.utcnow().isoformat(),
            "type": "situation_update",
            "channel": "dashboard",
            "recipient": "ALL AGENCIES",
            "message": f"SITREP #{report.get('report_number', 1)}: "
                       f"{report.get('summary', 'Situation update issued')}",
            "priority": "high",
            "status": "delivered",
        }
        await self._broadcast("situation_update_sent", notification)
        return notification

    def _select_agencies(self, incident: Incident) -> list[str]:
        agency_map = {
            "structural_collapse": ["AFAD", "RedCrescent", "FireDept", "Hospital"],
            "trapped_persons":     ["AFAD", "RedCrescent"],
            "fire":                ["FireDept", "Police", "Hospital"],
            "gas_leak":            ["FireDept", "Police", "AFAD"],
            "medical_emergency":   ["Hospital", "RedCrescent"],
            "seismic_event":       ["AFAD", "RedCrescent", "Hospital", "Police", "FireDept", "MediaRelease"],
            "evacuation_needed":   ["Police", "AFAD", "MediaRelease"],
            "hospital_capacity":   ["Hospital", "RedCrescent", "AFAD"],
            "power_outage":        ["AFAD", "Police"],
        }
        return agency_map.get(incident.type, ["AFAD"])

    def _draft_message(self, incident: Incident, agency: str) -> str:
        priority_label = {
            "P1_CRITICAL": "🔴 CRITICAL",
            "P2_HIGH":     "🟠 HIGH",
            "P3_MEDIUM":   "🟡 MEDIUM",
            "P4_LOW":      "🟢 LOW",
        }.get(incident.priority or "P3_MEDIUM", "⚪ UNKNOWN")

        return (
            f"[AURORA ALERT] {priority_label} | {incident.type.upper().replace('_', ' ')} | "
            f"Location: {incident.location[0]:.4f}°N, {incident.location[1]:.4f}°E | "
            f"Severity: {incident.severity_score:.1f}/10 | "
            f"{incident.description[:200]} | "
            f"Resources assigned: {len(incident.assigned_resources)} | "
            f"Incident ID: {incident.id[:8]} | "
            f"Time: {datetime.utcnow().strftime('%H:%M:%S UTC')}"
        )

    async def _broadcast(self, event: str, data: dict):
        if self.ws_broadcast:
            await self.ws_broadcast(event, data)


# ─────────────────────────────────────────────────────────────────────────────

class MedicalAgent:
    """
    Medical Agent
    -------------
    Tracks hospital capacity, routes critical patients,
    and activates field hospitals when needed.
    """
    name = "medical"
    display_name = "Medical Agent"

    HOSPITALS = [
        {"name": "Izmir Atatürk Training Hospital", "location": [38.4367, 27.1426], "capacity": 800, "current": 620},
        {"name": "Tepecik Education Hospital",       "location": [38.4089, 27.1625], "capacity": 600, "current": 510},
        {"name": "Dokuz Eylül University Hospital",  "location": [38.3992, 27.2691], "capacity": 1000, "current": 780},
        {"name": "Buca Seyfi Demirsoy Hospital",     "location": [38.3850, 27.1856], "capacity": 350, "current": 200},
    ]

    def __init__(self, ws_broadcast=None):
        self.ws_broadcast = ws_broadcast

    async def assess_capacity(self) -> dict:
        """Assess current hospital capacity across the region."""
        assessment = []
        total_capacity = 0
        total_current = 0

        for h in self.HOSPITALS:
            available = h["capacity"] - h["current"]
            utilization = h["current"] / h["capacity"]
            status = "critical" if utilization > 0.90 else "high" if utilization > 0.75 else "normal"
            assessment.append({
                "name": h["name"],
                "location": h["location"],
                "capacity": h["capacity"],
                "current_occupancy": h["current"],
                "available_beds": available,
                "utilization_pct": round(utilization * 100, 1),
                "status": status,
            })
            total_capacity += h["capacity"]
            total_current += h["current"]

        overall_utilization = total_current / total_capacity
        field_hospital_needed = overall_utilization > 0.85

        result = {
            "hospitals": assessment,
            "total_capacity": total_capacity,
            "total_current": total_current,
            "total_available": total_capacity - total_current,
            "overall_utilization_pct": round(overall_utilization * 100, 1),
            "field_hospital_recommended": field_hospital_needed,
            "assessed_at": datetime.utcnow().isoformat(),
        }

        await self._broadcast("medical_capacity_update", result)
        return result

    async def route_critical_patients(self, incident: Incident) -> dict:
        """Find nearest hospital with available capacity for critical patients."""
        import math
        best_hospital = None
        best_score = -1

        for h in self.HOSPITALS:
            available = h["capacity"] - h["current"]
            if available <= 0:
                continue
            dist = math.sqrt(
                (h["location"][0] - incident.location[0]) ** 2 +
                (h["location"][1] - incident.location[1]) ** 2
            )
            # Score: more available + closer = better
            score = (available / h["capacity"]) - (dist * 10)
            if score > best_score:
                best_score = score
                best_hospital = h

        if not best_hospital:
            return {"error": "All hospitals at critical capacity — field hospital required"}

        result = {
            "recommended_hospital": best_hospital["name"],
            "location": best_hospital["location"],
            "available_beds": best_hospital["capacity"] - best_hospital["current"],
            "incident_id": incident.id,
            "routing_note": "Route via main arterial roads — avoid collapsed bridge zones",
        }

        await self._broadcast("patient_routing", result)
        return result

    async def _broadcast(self, event: str, data: dict):
        if self.ws_broadcast:
            await self.ws_broadcast(event, data)


# ─────────────────────────────────────────────────────────────────────────────

class SituationReporterAgent:
    """
    Situation Reporter Agent
    ------------------------
    Generates the Common Operating Picture (COP) —
    a unified real-time dashboard of all incidents,
    resources, communications, and system health.
    """
    name = "situation_reporter"
    display_name = "Situation Reporter Agent"

    def __init__(self, ws_broadcast=None):
        self.ws_broadcast = ws_broadcast
        self._report_counter = 0

    async def generate_cop(self, scenario_name: str = "Active Scenario") -> dict:
        """Generate a full Common Operating Picture report."""
        self._report_counter += 1

        stats        = await store.get_stats()
        incidents    = await store.list_incidents(limit=100)
        resources    = await store.list_resources()
        audit_log    = await store.get_audit_log(limit=50)
        hitl_pending = await store.list_pending_hitl()

        # Priority breakdown
        priority_counts = {"P1_CRITICAL": 0, "P2_HIGH": 0, "P3_MEDIUM": 0, "P4_LOW": 0}
        for inc in incidents:
            p = inc.priority or "P4_LOW"
            priority_counts[p] = priority_counts.get(p, 0) + 1

        # Resource breakdown
        resource_breakdown = {}
        for r in resources:
            resource_breakdown[r.type] = resource_breakdown.get(r.type, {"total": 0, "available": 0, "dispatched": 0})
            resource_breakdown[r.type]["total"] += 1
            if r.status == "available":
                resource_breakdown[r.type]["available"] += 1
            elif r.status in ("dispatched", "en_route", "on_scene"):
                resource_breakdown[r.type]["dispatched"] += 1

        # Recent activity (last 10 audit entries)
        recent_activity = [
            {
                "time": e.timestamp.strftime("%H:%M:%S"),
                "agent": e.agent,
                "action": e.action,
                "details": e.details or "",
            }
            for e in audit_log[-10:]
        ]

        cop = {
            "report_number": self._report_counter,
            "scenario": scenario_name,
            "generated_at": datetime.utcnow().isoformat(),
            "system_status": "ACTIVE",

            "summary": (
                f"{stats['active_incidents']} active incidents "
                f"({priority_counts['P1_CRITICAL']} critical) | "
                f"{stats['dispatched_resources']} resources deployed | "
                f"{stats['verified_signals']} signals verified | "
                f"{stats['filtered_signals']} filtered"
            ),

            "signal_stats": {
                "total_received":   stats["total_signals"],
                "verified":         stats["verified_signals"],
                "filtered":         stats["filtered_signals"],
                "filter_rate_pct":  round(
                    stats["filtered_signals"] / max(1, stats["total_signals"]) * 100, 1
                ),
            },

            "incident_stats": {
                "total":   stats["total_incidents"],
                "active":  stats["active_incidents"],
                "by_priority": priority_counts,
            },

            "resource_stats": {
                "total":      stats["total_resources"],
                "available":  stats["available_resources"],
                "deployed":   stats["dispatched_resources"],
                "by_type":    resource_breakdown,
            },

            "pending_approvals": stats["pending_hitl"],
            "audit_entries":     stats["audit_entries"],

            "active_incidents": [
                {
                    "id":          inc.id[:8],
                    "type":        inc.type,
                    "priority":    inc.priority,
                    "severity":    inc.severity_score,
                    "location":    inc.location,
                    "status":      inc.status,
                    "resources":   len(inc.assigned_resources),
                }
                for inc in incidents
                if inc.status not in ("resolved", "closed")
            ][:20],

            "recent_activity": recent_activity,
        }

        await self._broadcast("cop_generated", cop)
        return cop

    async def _broadcast(self, event: str, data: dict):
        if self.ws_broadcast:
            await self.ws_broadcast(event, data)
