"""
Verification Agent
------------------
Responsible for:
 - Scoring each signal's credibility using multi-source cross-validation
 - Filtering duplicates
 - Flagging low-confidence signals for corroboration
 - Marking signals as verified or rejected
"""

from models.signal import CrisisSignal
from database.store import store
from security.audit_trail import audit
from security.credibility import (
    score_signal, classify_signal,
    needs_corroboration, should_auto_reject
)
from models.audit import AgentIdentity


class VerificationAgent:
    name = "verification"
    display_name = "Verification Agent"

    def __init__(self, ws_broadcast=None):
        self.ws_broadcast = ws_broadcast
        self.stats = {
            "total_processed": 0,
            "verified": 0,
            "rejected": 0,
            "duplicates": 0,
            "needs_corroboration": 0,
        }

    async def verify(self, signal: CrisisSignal) -> dict:
        """
        Score and classify a single signal.
        Returns verdict dict with action recommendation.
        """
        self.stats["total_processed"] += 1

        # Get existing signals for cross-validation
        existing = await store.get_recent_signals(minutes=60)
        existing = [s for s in existing if s.id != signal.id]

        # Score credibility
        score = score_signal(signal, existing)
        signal.credibility_score = score
        classification = classify_signal(score)

        verdict = {
            "signal_id": signal.id,
            "credibility_score": score,
            "classification": classification,
            "is_duplicate": signal.is_duplicate,
            "action": "",
            "reason": "",
        }

        if signal.is_duplicate:
            self.stats["duplicates"] += 1
            verdict["action"] = "reject"
            verdict["reason"] = "Duplicate signal from same source and location"
            await audit.signal_rejected(signal.id, "duplicate")
            await self._broadcast("signal_filtered", {
                "signal_id": signal.id,
                "reason": "duplicate",
                "credibility_score": score,
            })
            return verdict

        if should_auto_reject(score):
            self.stats["rejected"] += 1
            verdict["action"] = "reject"
            verdict["reason"] = f"Credibility score {score:.2f} below auto-reject threshold"
            signal.verified = False
            await store.save_signal(signal)
            await audit.signal_rejected(signal.id, f"low credibility: {score:.2f}")
            await self._broadcast("signal_filtered", {
                "signal_id": signal.id,
                "reason": "low_credibility",
                "credibility_score": score,
            })
            return verdict

        if needs_corroboration(score):
            self.stats["needs_corroboration"] += 1
            verdict["action"] = "hold_for_corroboration"
            verdict["reason"] = f"Score {score:.2f} requires corroboration before action"
            # Still save — may get corroborated later
            await store.save_signal(signal)
            return verdict

        # Verified
        self.stats["verified"] += 1
        signal.verified = True
        await store.save_signal(signal)
        await audit.signal_verified(signal.id, score)

        verdict["action"] = "proceed"
        verdict["reason"] = f"Credibility {classification} ({score:.2f}) — cleared for triage"

        await self._broadcast("signal_verified", {
            "signal_id": signal.id,
            "credibility_score": score,
            "classification": classification,
            "type": signal.type,
            "severity": signal.severity,
            "location": signal.location,
        })

        return verdict

    async def verify_batch(self, signals: list[CrisisSignal]) -> dict:
        """
        Verify a batch of signals. Returns summary stats.
        Used after bulk ingestion.
        """
        verdicts = []
        for signal in signals:
            verdict = await self.verify(signal)
            verdicts.append(verdict)

        verified = [v for v in verdicts if v["action"] == "proceed"]
        rejected = [v for v in verdicts if v["action"] == "reject"]
        held = [v for v in verdicts if v["action"] == "hold_for_corroboration"]

        return {
            "total": len(verdicts),
            "verified": len(verified),
            "rejected": len(rejected),
            "held_for_corroboration": len(held),
            "verified_signal_ids": [v["signal_id"] for v in verified],
        }

    def get_stats(self) -> dict:
        return self.stats.copy()

    async def _broadcast(self, event: str, data: dict):
        if self.ws_broadcast:
            await self.ws_broadcast(event, data)
