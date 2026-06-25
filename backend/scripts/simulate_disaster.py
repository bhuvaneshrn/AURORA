#!/usr/bin/env python3
"""
AURORA Disaster Simulator — India Scenarios
--------------------------------------------
Two Indian earthquake scenarios:
  - kutch   : M6.8 near Bhuj, Gujarat (most seismically active zone in India)
  - delhi   : M5.9 near Delhi NCR (high population density)

Usage:
    python scripts/simulate_disaster.py
    python scripts/simulate_disaster.py --scenario kutch
    python scripts/simulate_disaster.py --scenario delhi --delay 1.5
"""

import asyncio
import httpx
import random
import argparse
from datetime import datetime

# ── India Scenarios ──────────────────────────────────────────────────────────

SCENARIOS = {
    "kutch": {
        "name": "Gujarat Earthquake — M6.8 (Kutch Region)",
        "epicenter": [23.2500, 70.0500],   # Bhuj, Gujarat
        "magnitude": 6.8,
        "affected_radius_deg": 0.35,
        "note": "Kutch region is India's most seismically active zone (2001 Bhuj quake M7.7)"
    },
    "delhi": {
        "name": "Delhi NCR Earthquake — M5.9",
        "epicenter": [28.6139, 77.2090],   # Delhi
        "magnitude": 5.9,
        "affected_radius_deg": 0.20,
        "note": "Delhi lies in seismic zone IV — high risk"
    },
    "mumbai": {
        "name": "Mumbai Offshore Earthquake — M5.5",
        "epicenter": [18.9322, 72.8264],   # Mumbai
        "magnitude": 5.5,
        "affected_radius_deg": 0.15,
        "note": "Arabian Sea offshore fault — tsunami risk zone"
    },
}

# ── Signal Templates ─────────────────────────────────────────────────────────

WAVE1 = [
    {"type": "seismic_event",       "source": "usgs_api",       "severity": 10, "credibility_score": 0.97, "verified": True},
    {"type": "seismic_event",       "source": "noaa_seismic",   "severity": 9,  "credibility_score": 0.98, "verified": True},
    {"type": "structural_collapse", "source": "sensor_network", "severity": 9,  "credibility_score": 0.88},
    {"type": "power_outage",        "source": "utility_sensor", "severity": 7,  "credibility_score": 0.85},
    {"type": "gas_leak",            "source": "sensor_network", "severity": 8,  "credibility_score": 0.82},
]

WAVE2 = [
    {"type": "trapped_persons",     "source": "emergency_call",  "severity": 9, "credibility_score": 0.72, "affected_count": 12},
    {"type": "structural_collapse", "source": "emergency_call",  "severity": 8, "credibility_score": 0.70},
    {"type": "medical_emergency",   "source": "hospital_system", "severity": 8, "credibility_score": 0.91, "affected_count": 20},
    {"type": "fire",                "source": "emergency_call",  "severity": 7, "credibility_score": 0.68},
    {"type": "road_blocked",        "source": "field_report",    "severity": 5, "credibility_score": 0.65},
    {"type": "hospital_capacity",   "source": "hospital_system", "severity": 7, "credibility_score": 0.91},
    {"type": "trapped_persons",     "source": "emergency_call",  "severity": 9, "credibility_score": 0.74, "affected_count": 6},
]

WAVE3 = [
    {"type": "fire",                "source": "social_media", "severity": 9,  "credibility_score": 0.18},
    {"type": "structural_collapse", "source": "social_media", "severity": 7,  "credibility_score": 0.35},
    {"type": "trapped_persons",     "source": "social_media", "severity": 8,  "credibility_score": 0.28, "affected_count": 50},
    {"type": "road_blocked",        "source": "social_media", "severity": 4,  "credibility_score": 0.45},
    {"type": "gas_leak",            "source": "social_media", "severity": 9,  "credibility_score": 0.15},
    {"type": "aftershock",          "source": "social_media", "severity": 4,  "credibility_score": 0.40},
    {"type": "fire",                "source": "social_media", "severity": 5,  "credibility_score": 0.55},
    {"type": "structural_collapse", "source": "social_media", "severity": 7,  "credibility_score": 0.35, "is_duplicate": True},
    {"type": "fire",                "source": "social_media", "severity": 9,  "credibility_score": 0.18, "is_duplicate": True},
]

WAVE4 = [
    {"type": "structural_collapse", "source": "official_feed",  "severity": 9, "credibility_score": 0.93, "verified": True},
    {"type": "evacuation_needed",   "source": "fema_feed",      "severity": 8, "credibility_score": 0.95, "verified": True},
    {"type": "medical_emergency",   "source": "hospital_system","severity": 9, "credibility_score": 0.92, "verified": True, "affected_count": 34},
    {"type": "aftershock",          "source": "usgs_api",       "severity": 5, "credibility_score": 0.97, "verified": True},
    {"type": "water_main_break",    "source": "utility_sensor", "severity": 6, "credibility_score": 0.86},
]


def jitter(center: list, radius: float) -> list:
    return [
        round(center[0] + random.uniform(-radius, radius), 5),
        round(center[1] + random.uniform(-radius, radius), 5),
    ]


def build(template: dict, scenario: dict, spread: float = 1.0) -> dict:
    s = dict(template)
    s["location"]  = jitter(scenario["epicenter"], scenario["affected_radius_deg"] * spread)
    s["timestamp"] = datetime.utcnow().isoformat()
    s.setdefault("verified", False)
    s.setdefault("is_duplicate", False)
    s.setdefault("details", f"{s['type'].replace('_',' ').title()} reported near epicenter")
    return s


async def send(signal: dict, api: str, client: httpx.AsyncClient) -> bool:
    try:
        r = await client.post(
            f"{api}/api/signals/inject/single",
            json={"signal": signal},
            timeout=10,
        )
        return r.status_code == 200
    except Exception as e:
        print(f"  ⚠  {e}")
        return False


async def run(scenario_key="kutch", api="http://localhost:8000", delay=1.2, wave_pause=4.0):
    sc = SCENARIOS[scenario_key]

    print()
    print("╔══════════════════════════════════════════════════════╗")
    print(f"║  🇮🇳 AURORA Disaster Simulator — India               ║")
    print(f"║  Scenario : {sc['name'][:42]:<42}║")
    print(f"║  Epicenter: {sc['epicenter'][0]}°N, {sc['epicenter'][1]}°E             ║")
    print(f"║  Note     : {sc['note'][:42]:<42}║")
    print("╚══════════════════════════════════════════════════════╝")
    print()

    # Verify backend alive
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{api}/")
            if r.status_code != 200:
                print("❌  Backend not responding. Start it first.")
                return
            print("✅  Backend connected\n")
    except Exception:
        print(f"❌  Cannot reach backend at {api}")
        print("    Run:  python -m uvicorn main:app --host 0.0.0.0 --port 8000")
        return

    async with httpx.AsyncClient() as client:

        # Wave 1
        print("⚡ WAVE 1 — Seismic detection (IMD / USGS sensors)")
        for t in WAVE1:
            sig  = build(t, sc, spread=0.1)
            ok   = await send(sig, api, client)
            mark = "✅" if ok else "❌"
            print(f"  {mark} [{sig['source']:<18}] {sig['type']:<25} sev={sig['severity']}  cred={sig['credibility_score']:.2f}")
            await asyncio.sleep(delay)

        print(f"\n  ⏳ {wave_pause}s — agents processing...\n")
        await asyncio.sleep(wave_pause)

        # Wave 2
        print("🚨 WAVE 2 — NDRF / first responder reports")
        for t in WAVE2:
            sig  = build(t, sc, spread=0.5)
            ok   = await send(sig, api, client)
            mark = "✅" if ok else "❌"
            print(f"  {mark} [{sig['source']:<18}] {sig['type']:<25} sev={sig['severity']}  cred={sig['credibility_score']:.2f}")
            await asyncio.sleep(delay)

        print(f"\n  ⏳ {wave_pause}s — triage & resource allocation...\n")
        await asyncio.sleep(wave_pause)

        # Wave 3
        print("📱 WAVE 3 — Social media flood (watch the filter!)")
        for t in WAVE3:
            sig  = build(t, sc, spread=1.0)
            ok   = await send(sig, api, client)
            mark = "✅" if ok else "❌"
            flag = " ← MISINFO" if sig["credibility_score"] < 0.20 else \
                   " ← DUPLICATE" if sig.get("is_duplicate") else ""
            print(f"  {mark} [{sig['source']:<18}] {sig['type']:<25} cred={sig['credibility_score']:.2f}{flag}")
            await asyncio.sleep(delay * 0.8)

        print(f"\n  ⏳ {wave_pause + 2}s — verification filtering...\n")
        await asyncio.sleep(wave_pause + 2)

        # Wave 4
        print("🏛  WAVE 4 — NDMA / official confirmations")
        for t in WAVE4:
            sig  = build(t, sc, spread=0.4)
            ok   = await send(sig, api, client)
            mark = "✅" if ok else "❌"
            print(f"  {mark} [{sig['source']:<18}] {sig['type']:<25} sev={sig['severity']}  ✓ VERIFIED")
            await asyncio.sleep(delay)

        print()
        print("╔══════════════════════════════════════════════════╗")
        print("║  ✅  Simulation complete!                         ║")
        print("║  Dashboard → http://localhost:5173                ║")
        print("╚══════════════════════════════════════════════════╝")
        print()

        # Final stats
        try:
            r = await client.get(f"{api}/api/stats", timeout=5)
            s = r.json()
            print("  📊 Final Stats:")
            print(f"  📡 Signals  : {s['total_signals']} received | {s['verified_signals']} verified | {s['filtered_signals']} filtered")
            print(f"  🆕 Incidents: {s['total_incidents']} created | {s['critical_incidents']} critical")
            print(f"  🚑 Resources: {s['dispatched_resources']} deployed of {s['total_resources']}")
            print(f"  ⚠️  Approvals: {s['pending_hitl']} pending")
            print(f"  📋 Audit log: {s['audit_entries']} entries")
        except Exception:
            pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="AURORA India Disaster Simulator")
    p.add_argument("--scenario",   default="kutch", choices=list(SCENARIOS.keys()),
                   help="kutch (Gujarat M6.8) | delhi (NCR M5.9) | mumbai (offshore M5.5)")
    p.add_argument("--api",        default="http://localhost:8000")
    p.add_argument("--delay",      type=float, default=1.2)
    p.add_argument("--wave-delay", type=float, default=4.0)
    args = p.parse_args()

    asyncio.run(run(
        scenario_key=args.scenario,
        api=args.api,
        delay=args.delay,
        wave_pause=args.wave_delay,
    ))
