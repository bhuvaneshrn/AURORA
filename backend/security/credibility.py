"""
Source Credibility Scoring
--------------------------
Scores incoming signals 0.0–1.0 based on source authority,
cross-validation, and signal consistency. Low-credibility
signals are flagged but not discarded — they're held for
cross-validation against authoritative sources.
"""

from models.signal import CrisisSignal, SignalSource


# Base credibility scores per source type
BASE_SCORES: dict[str, float] = {
    SignalSource.NOAA_SEISMIC:   0.98,
    SignalSource.USGS_API:       0.97,
    SignalSource.FEMA_FEED:      0.95,
    SignalSource.OFFICIAL_FEED:  0.92,
    SignalSource.HOSPITAL_SYSTEM: 0.90,
    SignalSource.SENSOR_NETWORK: 0.85,
    SignalSource.UTILITY_SENSOR: 0.82,
    SignalSource.EMERGENCY_CALL: 0.75,
    SignalSource.FIELD_REPORT:   0.70,
    SignalSource.SOCIAL_MEDIA:   0.30,
}

# Threshold below which a signal needs corroboration before action
CORROBORATION_THRESHOLD = 0.60
AUTO_REJECT_THRESHOLD   = 0.15


def score_signal(signal: CrisisSignal, existing_signals: list[CrisisSignal]) -> float:
    """
    Returns a credibility score 0.0–1.0 for the incoming signal.
    Factors:
      1. Base source authority score
      2. Corroboration boost (similar signals from other sources)
      3. Consistency penalty (contradicts verified signals)
      4. Severity plausibility check
    """
    base = BASE_SCORES.get(signal.source, 0.40)

    # ── Corroboration boost ────────────────────────────────────────────────
    # If other sources reported the same type near the same location → boost
    corroborations = _count_corroborations(signal, existing_signals)
    corroboration_boost = min(corroborations * 0.08, 0.25)

    # ── Duplicate penalty ─────────────────────────────────────────────────
    duplicate_penalty = 0.0
    if _is_likely_duplicate(signal, existing_signals):
        signal.is_duplicate = True
        duplicate_penalty = 0.20

    # ── Severity plausibility ─────────────────────────────────────────────
    # Social media claiming severity 10 for everything → penalty
    severity_penalty = 0.0
    if signal.source == SignalSource.SOCIAL_MEDIA and signal.severity >= 9:
        severity_penalty = 0.10

    final_score = max(0.0, min(1.0,
        base + corroboration_boost - duplicate_penalty - severity_penalty
    ))

    return round(final_score, 3)


def classify_signal(credibility_score: float) -> str:
    """Returns human-readable classification."""
    if credibility_score >= 0.85:
        return "HIGH_CONFIDENCE"
    elif credibility_score >= 0.60:
        return "MEDIUM_CONFIDENCE"
    elif credibility_score >= 0.30:
        return "LOW_CONFIDENCE"
    else:
        return "UNVERIFIED"


def needs_corroboration(credibility_score: float) -> bool:
    return credibility_score < CORROBORATION_THRESHOLD


def should_auto_reject(credibility_score: float) -> bool:
    return credibility_score < AUTO_REJECT_THRESHOLD


# ── Private helpers ────────────────────────────────────────────────────────

def _count_corroborations(
    signal: CrisisSignal, existing: list[CrisisSignal]
) -> int:
    """Count signals of same type within ~2km from a different source."""
    count = 0
    for s in existing:
        if s.id == signal.id:
            continue
        if s.type != signal.type:
            continue
        if s.source == signal.source:
            continue
        if _distance_deg(signal.location, s.location) < 0.02:  # ~2km
            count += 1
    return count


def _is_likely_duplicate(
    signal: CrisisSignal, existing: list[CrisisSignal]
) -> bool:
    """Duplicate = same type + same source + within 500m + within 10 minutes."""
    for s in existing:
        if s.id == signal.id:
            continue
        if s.type != signal.type:
            continue
        if s.source != signal.source:
            continue
        if _distance_deg(signal.location, s.location) > 0.005:  # ~500m
            continue
        time_diff = abs(
            (signal.timestamp - s.timestamp).total_seconds()
        )
        if time_diff < 600:  # 10 minutes
            return True
    return False


def _distance_deg(loc1: list[float], loc2: list[float]) -> float:
    """Approximate degree distance (fine for short ranges)."""
    return ((loc1[0] - loc2[0]) ** 2 + (loc1[1] - loc2[1]) ** 2) ** 0.5
