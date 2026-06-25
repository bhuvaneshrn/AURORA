# AURORA Security & Governance

## Overview

AURORA operates in a life-safety context. Every automated decision can affect resource deployment during a disaster. The security layer ensures:
1. No harmful action executes without appropriate authorization
2. Every decision is traceable and auditable
3. Low-quality signals never drive high-impact actions
4. Sensitive personal data never leaks into public reports

---

## Layer 1: Source Credibility Scoring

Every incoming signal is scored 0.0–1.0 before it enters the pipeline.

### Scoring Formula
```
final_score = base_score
            + corroboration_boost (up to +0.25)
            - duplicate_penalty  (-0.20 if duplicate)
            - severity_penalty   (-0.10 if social media claims severity ≥9)
```

### Base Scores by Source
| Source | Base Score | Rationale |
|--------|-----------|-----------|
| NOAA Seismic | 0.98 | Government sensor network |
| USGS API | 0.97 | Government sensor network |
| FEMA Feed | 0.95 | Federal emergency agency |
| Official Feed | 0.92 | Verified government channel |
| Hospital System | 0.90 | Direct institutional data |
| Sensor Network | 0.85 | IoT sensors, generally reliable |
| Emergency Call | 0.75 | First-person but unverified |
| Social Media | 0.30 | High noise, low verification |

### Thresholds
- **< 0.15** → Auto-reject (spam/noise)
- **0.15–0.60** → Hold for corroboration (needs confirming signal)
- **≥ 0.60** → Verified, proceed to triage

---

## Layer 2: Human-in-the-Loop (HITL) Gate

Every resource dispatch passes through tier classification before execution.

### Tier Definitions
| Tier | Trigger | Action |
|------|---------|--------|
| **TIER 1 — AUTO** | 1–3 unit dispatch, status updates, alerts | Executes immediately, logged |
| **TIER 2 — APPROVE** | 4–7 unit dispatch, field hospital, evacuation | Queued for human approval, 120s timeout |
| **TIER 3 — ESCALATE** | 8+ units, military request, lockdown | Escalated to senior officer, no auto-timeout |

### UI Approval Flow
1. HITL request appears in dashboard with AI reasoning
2. Human sees: action description, AI reasoning, estimated impact, resource list
3. Human clicks APPROVE or REJECT
4. System executes (or cancels) and logs the decision with operator identity

### Audit of HITL Decisions
Every HITL event generates two audit entries:
- `hitl_requested` — what the agent wanted to do and why
- `hitl_approved` / `hitl_rejected` — who decided and when

---

## Layer 3: Immutable Audit Trail

The audit log is append-only. No entry is ever deleted or modified.

### What Is Logged
- Every signal received, verified, or rejected
- Every incident created, updated, or resolved
- Every resource dispatch (with approver identity)
- Every HITL request and resolution
- Every notification sent
- Every agent decision with reasoning

### Audit Entry Schema
```python
AuditEntry(
    id:          UUID,
    timestamp:   datetime (UTC),
    agent:       AgentIdentity,
    action:      AuditAction,
    incident_id: str | None,
    resource_id: str | None,
    signal_id:   str | None,
    details:     str,
    approved_by: str | None,   # populated for HITL-approved actions
)
```

### Production Note
In production, this maps to a PostgreSQL table with:
- No `UPDATE` or `DELETE` privileges for the application user
- Row-level security policies
- Point-in-time recovery enabled

---

## Layer 4: PII Redaction

Before any signal detail or situation report is broadcast publicly, it passes through `pii_redaction.redact()`.

### Patterns Stripped
- Phone numbers (international + local formats)
- Email addresses
- SSN / Turkish TC identity numbers
- Names with "Caller:", "Victim:", "Patient:" prefixes
- Street addresses

### Where Applied
- Comms Coordinator messages before agency dispatch
- Situation Reporter public summaries
- Any audit entry `details` field containing free-text from social signals

---

## Layer 5: Graceful Degradation

If any external API fails (USGS, FEMA, Google Maps):
- Signal Ingestion falls back to demo data
- Routing falls back to Haversine calculation
- The pipeline continues — no single API failure halts response
- All fallbacks are logged in the audit trail
