"""
Signal Ingestion Agent
----------------------
Responsible for:
 - Receiving raw crisis signals from all sources (NOAA, USGS, social, sensors)
 - Normalizing them into CrisisSignal objects
 - Fetching real USGS earthquake data via MCP
 - Queuing signals for the Verification Agent
"""

import json
from datetime import datetime
from typing import Optional

from models.signal import CrisisSignal, SignalSource, SignalType
from database.store import store
from security.audit_trail import audit
from models.audit import AgentIdentity, AuditAction


class SignalIngestionAgent:
    name = "signal_ingestion"
    display_name = "Signal Ingestion Agent"

    def __init__(self, ws_broadcast=None):
        self.ws_broadcast = ws_broadcast  # WebSocket broadcast function

    async def process_signal(self, raw: dict) -> Optional[CrisisSignal]:
        """
        Accept a raw signal dict (from simulator, API, or MCP tool call)
        and normalize into a CrisisSignal.
        """
        try:
            # Map raw source string to enum
            source_str = raw.get("source", "social_media")
            try:
                source = SignalSource(source_str)
            except ValueError:
                source = SignalSource.SOCIAL_MEDIA

            # Map raw type string to enum
            type_str = raw.get("type", "unknown")
            try:
                sig_type = SignalType(type_str)
            except ValueError:
                sig_type = SignalType.UNKNOWN

            signal = CrisisSignal(
                type=sig_type,
                source=source,
                severity=max(1, min(10, int(raw.get("severity", 5)))),
                location=raw.get("location", [0.0, 0.0]),
                details=raw.get("details", ""),
                verified=raw.get("verified", False),
                credibility_score=float(raw.get("credibility_score", 0.5)),
                is_duplicate=raw.get("is_duplicate", False),
                affected_count=raw.get("affected_count"),
                raw_data=raw,
            )

            # Override timestamp if provided
            if "timestamp" in raw:
                try:
                    signal.timestamp = datetime.fromisoformat(raw["timestamp"])
                except Exception:
                    pass

            # Persist to store
            await store.save_signal(signal)

            # Audit
            await audit.signal_received(
                AgentIdentity.SIGNAL_INGESTION,
                signal.id,
                source_str,
            )

            # Broadcast to WebSocket clients
            if self.ws_broadcast:
                await self.ws_broadcast("signal_received", {
                    "signal_id": signal.id,
                    "type": signal.type,
                    "source": signal.source,
                    "severity": signal.severity,
                    "location": signal.location,
                    "details": signal.details,
                    "timestamp": signal.timestamp.isoformat(),
                })

            return signal

        except Exception as e:
            print(f"[SignalIngestionAgent] Error processing signal: {e}")
            return None

    async def ingest_batch(self, signals: list[dict]) -> list[CrisisSignal]:
        """Process a batch of signals (e.g. from simulator)."""
        results = []
        for raw in signals:
            signal = await self.process_signal(raw)
            if signal:
                results.append(signal)
        return results

    async def fetch_usgs_data(self, mcp_tools) -> list[CrisisSignal]:
        """
        Call the MCP tool to fetch real USGS earthquake data
        and convert to CrisisSignals.
        """
        try:
            result = await mcp_tools.call("fetch_usgs_earthquakes", {
                "min_magnitude": 4.0,
                "hours_back": 48,
                "latitude": 38.42,
                "longitude": 27.14,
                "radius_km": 500,
            })
            data = json.loads(result)
            signals = []
            for event in data.get("events", []):
                raw = {
                    "type": "seismic_event",
                    "source": "usgs_api",
                    "severity": min(10, int(event.get("magnitude", 5) * 1.2)),
                    "location": event.get("location", [0, 0]),
                    "details": f"M{event.get('magnitude')} - {event.get('place', 'Unknown')}",
                    "verified": True,
                    "credibility_score": 0.97,
                    "raw_data": event,
                }
                signal = await self.process_signal(raw)
                if signal:
                    signals.append(signal)
            return signals
        except Exception as e:
            print(f"[SignalIngestionAgent] USGS fetch error: {e}")
            return []
