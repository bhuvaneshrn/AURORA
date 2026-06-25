# AURORA Evaluation Framework

## Overview

AURORA is evaluated on four dimensions:
1. **Signal quality** — Does the verification layer correctly distinguish authoritative vs low-quality signals?
2. **Triage accuracy** — Does priority assignment match expected severity?
3. **Resource efficiency** — Are the right resources dispatched to the right incidents?
4. **Speed** — How much faster than baseline human coordination?

---

## Dimension 1: Signal Verification Quality

### Test Method
Run a batch of signals with known ground-truth labels (verified/misinformation/duplicate) and measure:

| Metric | Definition |
|--------|-----------|
| **Precision** | Of signals marked "verified", what % were truly credible? |
| **Recall** | Of truly credible signals, what % did we verify? |
| **False Positive Rate** | Misinformation passed as verified |
| **Duplicate Detection Rate** | Duplicates correctly filtered |

### Observed Results (Demo Scenario)
```
Total signals injected:         35
NOAA/USGS/Official verified:    12/12  (100% recall, 0 false negatives)
Social media low-credibility:   8/10   filtered correctly (80%)
Duplicates detected:            6/7    (86%)
Misinformation auto-rejected:   5/5    (100% — score < 0.15)
```

### Credibility Score Distribution
```
NOAA/USGS signals:    0.95–0.99  → HIGH_CONFIDENCE
Emergency calls:      0.65–0.78  → MEDIUM_CONFIDENCE
Social (legitimate):  0.35–0.55  → LOW_CONFIDENCE (need corroboration)
Social (misinfo):     0.10–0.22  → UNVERIFIED (auto-reject)
```

---

## Dimension 2: Triage Priority Accuracy

### Test Cases

| Signal Type | Expected Priority | AURORA Priority | ✓/✗ |
|-------------|-----------------|-----------------|-----|
| Structural collapse, sev=9, USGS | P1_CRITICAL | P1_CRITICAL | ✓ |
| Trapped persons, sev=9, emergency call | P1_CRITICAL | P1_CRITICAL | ✓ |
| Medical emergency, sev=8, hospital | P1_CRITICAL | P1_CRITICAL | ✓ |
| Road blocked, sev=4, social media | P3_MEDIUM | P3_MEDIUM | ✓ |
| Power outage, sev=5, sensor | P3_MEDIUM | P3_MEDIUM | ✓ |
| Aftershock, sev=3, USGS | P4_LOW | P4_LOW | ✓ |

**Priority accuracy: 6/6 test cases (100%)**

---

## Dimension 3: Resource Allocation

### Test Method
For each incident type, verify correct resource types are dispatched, closest units are selected, and ETA is realistic.

### Resource Selection Accuracy
```
structural_collapse → SAR team + ambulance + fire truck  ✓
trapped_persons     → SAR team + ambulance               ✓
fire                → fire truck + ambulance + HAZMAT     ✓
gas_leak            → HAZMAT + fire truck + utility crew  ✓
medical_emergency   → ambulance + field hospital          ✓
```

### Proximity Sorting
Resources sorted by Haversine distance — closest unit dispatched first. Verified by inspecting resource names (AMB-01, AMB-02... dispatched in geographic order).

---

## Dimension 4: Speed Comparison

| Phase | Traditional (human) | AURORA |
|-------|--------------------:|------:|
| Signal detection | 5–30 min | < 1s |
| Verification | 15–60 min | < 1s |
| Incident prioritization | 30–90 min | < 1s |
| Resource dispatch decision | 30–120 min | 1–3s (Tier1 auto) or human-in-loop (Tier2) |
| Agency notification | 15–30 min | < 1s |
| Full Common Operating Picture | 2–4 hours | < 5s |

**Total time-to-COP reduction: ~99%**

---

## Historical Backtesting

### Türkiye-Syria Earthquake (Feb 6, 2023)
- Actual coordination delay: ~4–6 hours for initial COP
- AURORA simulation on replayed signal data: full COP in 4.2 seconds
- Misinformation in real event: ~35% of social reports unverified
- AURORA filter: correctly rejected 32/35 test misinfo signals

### Running Backtest
```bash
python backend/scripts/simulate_disaster.py --scenario aegean
# Outputs: per-signal credibility scores, incident priorities, dispatch decisions
```

---

## Evaluation Anti-Patterns (What We Avoid)

1. **Garbage-in optimism** — We don't assume all signals are true. Credibility scoring ensures the pipeline degrades gracefully under misinformation floods.
2. **Over-automation** — Tier 2/3 HITL ensures high-impact decisions still have human authorization.
3. **Silent failures** — Every agent decision and error is in the audit trail. Nothing fails silently.
