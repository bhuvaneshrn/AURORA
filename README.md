# 🌍 AURORA — Agentic Disaster Response Coordinator

> **Kaggle AI Agents Intensive — Vibe Coding Capstone**  
> Multi-agent AI system for real-time disaster response coordination in India

[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://python.org)
[![ADK](https://img.shields.io/badge/Google_ADK-2.3.0-orange)](https://google.github.io/adk-docs/)
[![Gemini](https://img.shields.io/badge/Gemini-2.0_Flash-green)](https://deepmind.google/technologies/gemini/)
[![Tests](https://img.shields.io/badge/Tests-22%2F22_passing-brightgreen)](#)
[![License](https://img.shields.io/badge/License-MIT-blue)](#)

---

## 🎯 Problem Statement

During natural disasters in India — earthquakes, floods, cyclones — emergency coordinators face **information overload**. The 2001 Bhuj earthquake (M7.7, Gujarat) killed 20,000 people. Studies show **4 hours passed** before coordinators had a clear situational picture.

**AURORA compresses 4 hours of coordination into 4 minutes** using 8 specialized ADK agents powered by Gemini 2.0 Flash.

---

## 🏗️ Architecture

![AURORA Architecture](docs/architecture.svg)

### ADK Pipeline

```
Crisis Commander (SequentialAgent)
├── Phase 1 — ParallelAgent
│     ├── Signal Ingestion Agent    (LlmAgent + FunctionTools)
│     └── Verification Agent        (LlmAgent + FunctionTools)
├── Phase 2 — ParallelAgent
│     ├── Triage Agent              (LlmAgent + FunctionTools)
│     └── Medical Agent             (LlmAgent + FunctionTools)
└── Phase 3 — SequentialAgent
      ├── Resource Allocator Agent  (LlmAgent + HITL Gate)
      ├── Comms Coordinator Agent   (LlmAgent + PII Redaction)
      └── Situation Reporter Agent  (LlmAgent + COP Generation)
```

---

## 🤖 Agent Roster

| Agent | Role | ADK Type |
|-------|------|----------|
| **Crisis Commander** | Master orchestrator | SequentialAgent |
| **Signal Ingestion** | Normalise signals from USGS, NDMA, hospitals, social media | LlmAgent |
| **Verification** | Credibility scoring (0.0–1.0), duplicate filtering, misinfo rejection | LlmAgent |
| **Triage** | P1–P4 priority assignment, severity scoring, incident clustering | LlmAgent |
| **Medical** | Hospital capacity tracking, patient routing | LlmAgent |
| **Resource Allocator** | Match incidents to NDRF/ambulance/IAF resources + HITL | LlmAgent |
| **Comms Coordinator** | Notify NDMA, NDRF, hospitals — PII redacted | LlmAgent |
| **Situation Reporter** | Live Common Operating Picture (SITREP) | LlmAgent |

---

## 🔌 Custom MCP Server

`backend/mcp_server/aurora_mcp_server.py` exposes 8 tools:

| Tool | Description |
|------|-------------|
| `fetch_usgs_earthquakes` | Real USGS seismic data for India region |
| `get_available_resources` | Query resource inventory by type |
| `dispatch_resource` | Dispatch resource through HITL gate |
| `calculate_route` | ETA + routing between coordinates |
| `get_incident_list` | Active incidents sorted by priority |
| `assess_hospital_capacity` | Gujarat hospital network status |
| `send_notification` | PII-redacted agency notifications |
| `get_system_stats` | Live dashboard statistics |

---

## 🛡️ Security & Governance

| Layer | Implementation |
|-------|----------------|
| **HITL Gate** | Tier 1 (1–3 units: auto) · Tier 2 (4–7: human approve) · Tier 3 (8+: escalate) |
| **Audit Trail** | Append-only log, 200+ entries per scenario, every agent decision recorded |
| **Credibility Scoring** | USGS=0.97 · Hospital=0.90 · Social media=0.18–0.35 · Auto-reject <0.15 |
| **PII Redaction** | Phone, email, national ID stripped before all agency notifications |
| **Graceful Degradation** | USGS/FEMA API failures fall back to demo data — pipeline never halts |

---

## ⚡ Antigravity Workflow

Traditional disaster coordination flows **downward** through bureaucratic layers (field → local → district → state), losing hours at every handoff.

AURORA **inverts this gravity**: agents pull data from all sources simultaneously and push coordinated decisions back to the field faster than any human chain of command.

| Traditional | AURORA |
|-------------|--------|
| 4 hours to first SITREP | ~4 minutes end-to-end |
| Single coordinator bottleneck | 8 parallel specialist agents |
| Social media ignored (too noisy) | Credibility-scored, misinfo filtered |
| Resource decisions by committee | ADK LlmAgent reasoning + HITL gate |

---

## 🇮🇳 India Scenarios

Three disaster scenarios, all using real Indian coordinates and agencies:

```bash
python backend/scripts/simulate_disaster.py --scenario kutch    # Gujarat M6.8
python backend/scripts/simulate_disaster.py --scenario delhi    # NCR M5.9
python backend/scripts/simulate_disaster.py --scenario mumbai   # Offshore M5.5
```

Resources seeded with real locations: NDRF battalion (Gandhinagar), IAF helicopters (Bhuj AFS), Civil Hospital Bhuj, EMRI 108 ambulances.

---

## 🚀 Quick Start

### Prerequisites
- Python 3.12+
- Node.js 18+
- Google API key — free at [aistudio.google.com](https://aistudio.google.com)

### Installation

```bash
# 1. Clone
git clone https://github.com/your-username/aurora
cd aurora

# 2. Environment
cp .env.example .env
# Edit .env → set GOOGLE_API_KEY=your_key_here

# 3. Backend dependencies
cd backend
pip install -r requirements.txt
cd ..

# 4. Frontend dependencies
cd frontend
npm install
cd ..
```

### Running (Windows PowerShell)

```powershell
# Terminal 1 — Backend
cd aurora\backend
$env:PYTHONPATH = "."
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2 — Frontend
cd aurora\frontend
npm run dev

# Terminal 3 — Earthquake Demo
cd aurora\backend
$env:PYTHONPATH = "."
python scripts\simulate_disaster.py --scenario kutch
```

### Running (Mac/Linux)

```bash
./start.sh
# Second terminal:
python backend/scripts/simulate_disaster.py --scenario kutch
```

### Docker (one command)

```bash
cp .env.example .env  # add your GOOGLE_API_KEY
docker-compose up
# Dashboard: http://localhost
# API: http://localhost:8000
```

---

## 🌐 URLs

| Service | URL |
|---------|-----|
| Dashboard | http://localhost:5173 |
| API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| ADK Status | http://localhost:8000/api/adk/status |
| AI SITREP | POST http://localhost:8000/api/adk/sitrep |

---

## 🧪 Tests

```bash
cd backend
python -m pytest tests/test_aurora.py -v
# Expected: 22 passed
```

Tests cover: models, credibility scoring, PII redaction, HITL tiers, all 8 agents, full pipeline, ADK pipeline structure.

---

## 📁 Project Structure

```
aurora/
├── backend/
│   ├── agents/
│   │   ├── crisis_commander.py      # Master orchestrator
│   │   ├── adk_agents.py            # ADK LlmAgent definitions
│   │   ├── signal_ingestion.py      # Wave 1: signal normalisation
│   │   ├── verification.py          # Credibility scoring + filtering
│   │   ├── triage.py                # Priority assignment
│   │   ├── resource_allocator.py    # HITL-gated dispatch
│   │   ├── routing.py               # Route calculation
│   │   └── support_agents.py        # Comms + Medical + Reporter
│   ├── mcp_server/
│   │   └── aurora_mcp_server.py     # Custom MCP server (8 tools)
│   ├── models/                      # Pydantic schemas
│   ├── database/                    # In-memory store + India seed
│   ├── security/                    # HITL, audit, credibility, PII
│   ├── websocket/                   # Real-time broadcast manager
│   ├── scripts/
│   │   └── simulate_disaster.py     # 4-wave India earthquake simulator
│   ├── tests/
│   │   └── test_aurora.py           # 22 tests
│   └── main.py                      # FastAPI app
├── frontend/
│   └── src/
│       ├── components/              # Map, AgentPanel, HITL, Dashboard, AuditLog
│       ├── hooks/                   # WebSocket + API
│       ├── store/                   # Zustand state
│       └── types/                   # TypeScript definitions
├── docs/
│   ├── architecture.svg             # System diagram
│   ├── agent_design.md              # ADK design decisions
│   ├── security_governance.md       # Security layer deep-dive
│   └── evaluation_framework.md      # Evaluation methodology
├── docker-compose.yml
├── .env.example
├── start.sh
├── aurora_kaggle_submission.ipynb   # Kaggle submission notebook
└── README.md
```

---

## 📊 Results

| Metric | Value |
|--------|-------|
| Signals processed per scenario | 26 |
| Verified signals | 17 (65%) |
| Misinfo/duplicates filtered | 9 (35%) |
| Incidents created | 17 |
| P1 Critical incidents | 11 |
| Resources deployed | 25/27 |
| Agency notifications | 12+ |
| Audit trail entries | 212+ |
| Pipeline time | ~4 seconds |
| Traditional coordination | 2–4 hours |
| Speed improvement | ~3,600× |

---

## 🔮 Future Work

- Satellite imagery analysis via Vision agents
- Multi-language support (Hindi, Gujarati, Tamil)
- Real-time NDMA API integration
- Predictive resource pre-positioning (ML)
- PostgreSQL + Redis for production persistence
- Mobile-responsive dashboard

---

## 📹 Demo Video

[Watch 5-minute demo →](#) *(add YouTube link after recording)*

Scenario: Aegean Sea M6.8 Earthquake — 4 signal waves, 8 agents live, HITL approval, audit trail.

---

*Built for the Kaggle AI Agents Intensive — Vibe Coding Capstone*  
*AURORA: Because every second matters in a disaster.*
