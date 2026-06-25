# AURORA Agent Design Documentation

## Philosophy

AURORA applies the **multi-agent paradigm** to disaster response because the domain demands it. A disaster is not a single-input, single-output problem — it is a simultaneous explosion of signals, decisions, and actions across multiple domains. No single LLM call can handle them all with the right tools.

Each agent is a **specialist** with a focused system prompt, a specific tool set, and a clear handoff contract with its neighbors.

---

## ADK Patterns Used

### 1. Parallel Execution (Phase 1 & 2)
```python
triage_task  = asyncio.create_task(triage_agent.triage_batch(verified_signals))
medical_task = asyncio.create_task(medical_agent.assess_capacity())
incidents, medical = await asyncio.gather(triage_task, medical_task)
```
TRIAGE and MEDICAL run simultaneously — neither depends on the other's output, so there's no reason to sequence them.

### 2. Sequential Pipeline (Phase 3)
```
Resource Allocator → Routing → Comms
```
These must sequence: you can't route a resource until it's allocated, and you can't notify agencies until the routing is known.

### 3. Event-Driven Orchestration
The Crisis Commander doesn't poll — it responds to incoming signal batches. Each `process_signals()` call triggers a full pipeline run. The WebSocket layer delivers results in real-time.

### 4. Tool-Augmented Agents
Every agent uses tools rather than hallucinating data:
- Signal Ingestion → `fetch_usgs_earthquakes` MCP tool
- Resource Allocator → `get_available_resources`, `dispatch_resource` MCP tools
- Routing → `calculate_route` MCP tool
- Comms → `send_notification` MCP tool

### 5. Human-in-the-Loop Gate (before_tool equivalent)
Every resource dispatch passes through the HITL gate before execution — equivalent to ADK's `before_tool_callback` pattern but implemented at the domain level for maximum visibility.

---

## Agent Specifications

### Crisis Commander (Orchestrator)
- **Role**: Master pipeline coordinator
- **Pattern**: Sequential outer loop, parallel inner tasks
- **State**: Session ID, scenario name, active flag
- **Inputs**: Raw signal batch
- **Outputs**: Pipeline summary dict + WebSocket broadcasts
- **Key method**: `process_signals()` → drives all phases

### Signal Ingestion Agent
- **Role**: Normalize all incoming signals to `CrisisSignal` schema
- **Tools**: USGS MCP tool, accepts raw HTTP POST from simulator
- **Key logic**: Source → enum mapping, timestamp normalization, batch processing
- **Output**: List of `CrisisSignal` objects in store

### Verification Agent
- **Role**: Score credibility, filter duplicates and misinformation
- **Key logic**: Multi-factor scoring (source authority + corroboration boost + duplicate penalty + severity plausibility)
- **Thresholds**: auto_reject < 0.15, needs_corroboration < 0.60, verified >= 0.60
- **Output**: Verdict dicts with `verified_signal_ids`

### Triage Agent
- **Role**: Convert verified signals → prioritized Incident records
- **Key logic**: Severity = `base_severity × type_multiplier × credibility_weight`
- **Clustering**: Merges nearby signals of same type (< 0.015° ≈ 1.5km)
- **Priority**: P1 (≥8.0), P2 (≥6.0), P3 (≥4.0), P4 (<4.0)
- **Output**: Incident records in store, WebSocket `incident_created` events

### Resource Allocator Agent
- **Role**: Match incidents to available resources + HITL gate
- **Key logic**: incident_type → required_resource_types map, proximity sort, tier classification
- **HITL tiers**: 1–3 units = TIER1 auto, 4–7 = TIER2 approve, 8+ = TIER3 escalate
- **Output**: Dispatch records, HITL requests, WebSocket `resource_dispatched` events

### Routing Agent
- **Role**: Calculate optimal routes for dispatched resources
- **Key logic**: Haversine formula (± 20% road factor), midpoint waypoints for map display
- **Output**: Route objects with origin, destination, waypoints, ETA

### Comms Coordinator Agent
- **Role**: Draft + send notifications to the right agencies
- **Key logic**: incident_type → agency_list map, PII-redacted message templates
- **Output**: Notification log, WebSocket `notification_sent` events

### Medical Agent
- **Role**: Track hospital capacity, route critical patients
- **Key logic**: Utilization scoring (available beds + proximity), field hospital threshold at 85%
- **Output**: Capacity assessment dict, patient routing recommendations

### Situation Reporter Agent
- **Role**: Generate Common Operating Picture
- **Key logic**: Aggregates all store state into unified SITREP
- **Output**: COP dict with signal stats, incident breakdown, resource status, recent activity
