import { useEffect, useRef, useCallback } from "react";
import { useAuroraStore } from "../store/auroraStore";
import type {
  Incident, Resource, AuditEntry,
  HITLRequest, Stats, AgentStatus, Route,
} from "../types";

const WS_URL  = import.meta.env.VITE_WS_URL  || "ws://localhost:8000/ws";
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const RECONNECT_DELAY = 3000;
const POLL_INTERVAL   = 3000;   // refresh stats/incidents/resources every 3s

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = any;

export function useWebSocket() {
  const wsRef          = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pollTimer      = useRef<ReturnType<typeof setInterval> | null>(null);

  const {
    setWsConnected, setStats, addIncident, updateIncident,
    setIncidents, setResources, updateResource, addRoute,
    setAuditLog, addHITLRequest, resolveHITL, setPendingHITL,
    setAgentStatus, setScenario, addNotification, resetAll,
  } = useAuroraStore();

  // ── Polling: refresh core data every 3s ──────────────────────────────────
  const startPolling = useCallback(() => {
    if (pollTimer.current) clearInterval(pollTimer.current);
    pollTimer.current = setInterval(async () => {
      try {
        const [stats, incidents, resources, hitl] = await Promise.all([
          fetch(`${API_URL}/api/stats`).then(r => r.json()),
          fetch(`${API_URL}/api/incidents?limit=100`).then(r => r.json()),
          fetch(`${API_URL}/api/resources`).then(r => r.json()),
          fetch(`${API_URL}/api/hitl/pending`).then(r => r.json()),
        ]);
        setStats(stats as Stats);
        setIncidents(incidents as Incident[]);
        setResources(resources as Resource[]);
        setPendingHITL(hitl as HITLRequest[]);
      } catch {
        // silently ignore — WS will notify of disconnects
      }
    }, POLL_INTERVAL);
  }, [setStats, setIncidents, setResources, setPendingHITL]);

  // ── WebSocket: only handles lightweight notification events ───────────────
  const handleEvent = useCallback((event: string, data: AnyData) => {
    switch (event) {

      // Full state on connect
      case "initial_state":
        if (data.stats)       setStats(data.stats as Stats);
        if (data.incidents)   setIncidents(data.incidents as Incident[]);
        if (data.resources)   setResources(data.resources as Resource[]);
        if (data.audit_log)   setAuditLog(data.audit_log as AuditEntry[]);
        if (data.pending_hitl) setPendingHITL(data.pending_hitl as HITLRequest[]);
        if (data.scenario)    setScenario(data.scenario as string, data.scenario_active as boolean);
        addNotification("system", "✅ Dashboard connected");
        break;

      case "system_ready":
        addNotification("system", data.message || "AURORA online");
        break;

      case "scenario_activated":
        setScenario(data.name as string, true);
        addNotification("scenario", `🌍 Scenario activated: ${data.name}`);
        break;

      case "scenario_reset":
        resetAll();
        addNotification("system", "↺ Scenario reset");
        break;

      // Pipeline events — just show in notification feed, polling handles data
      case "pipeline_started":
        addNotification("pipeline", `⚙️  Pipeline started — ${data.signal_count} signals`);
        break;

      case "pipeline_completed":
        addNotification("pipeline",
          `✓ Pipeline done: ${data.signals_verified} verified | ` +
          `${data.incidents_created} incidents | ${data.resources_dispatched} dispatched`
        );
        break;

      // Agent status updates — lightweight, safe to handle live
      case "agent_status":
        setAgentStatus(data as AgentStatus);
        break;

      // Signal events — notification only, no store write
      case "signal_received":
        addNotification("signal",
          `📡 ${String(data.type).replace(/_/g," ")} | ${data.source} | sev=${data.severity}`
        );
        break;

      case "signal_verified":
        addNotification("signal", `✅ Signal verified | cred=${Number(data.credibility_score).toFixed(2)}`);
        break;

      case "signal_filtered":
        addNotification("filter", `🚫 Filtered: ${data.reason}`);
        break;

      // Incident events — add to store (infrequent enough to be safe)
      case "incident_created":
        addIncident(data as Incident);
        addNotification("incident",
          `🆕 ${data.priority} — ${String(data.type).replace(/_/g," ")} | sev=${data.severity_score}`
        );
        break;

      case "incident_updated":
        updateIncident(data as Incident);
        break;

      // Resource dispatch — add route line on map
      case "resource_dispatched":
        updateResource(data as Resource);
        if (data.origin && data.destination) {
          addRoute({
            resource_id:   data.resource_id as string,
            resource_name: data.resource_name as string,
            resource_type: data.resource_type as string,
            origin:        data.origin as [number, number],
            destination:   data.destination as [number, number],
            distance_km:   0,
            eta_minutes:   data.eta_minutes as number,
            waypoints:     [data.origin, data.destination] as [number, number][],
          } as Route);
        }
        addNotification("resource",
          `🚑 ${data.resource_name} dispatched | ETA ${data.eta_minutes}min`
        );
        break;

      // HITL — critical, always handle immediately
      case "hitl_request":
        addHITLRequest(data as HITLRequest);
        if (data.tier !== "tier1_auto") {
          addNotification("hitl", `⚠️  APPROVAL NEEDED: ${data.action_description}`);
        }
        break;

      case "hitl_resolved":
        resolveHITL(data.hitl_id as string, data.resolution as string);
        addNotification("hitl",
          `${data.resolution === "approved" ? "✅" : "❌"} HITL ${data.resolution} by ${data.operator}`
        );
        break;

      // Comms / medical / routing — notification only
      case "notification_sent":
        addNotification("comms", `📢 ${data.agency} notified via ${data.channel}`);
        break;

      case "cop_generated":
        addNotification("report", `📊 SITREP #${data.report_number}: ${data.summary}`);
        break;

      case "medical_capacity_update":
        addNotification("medical", `🏥 Hospital utilization: ${data.overall_utilization_pct}%`);
        break;

      case "route_calculated":
        addNotification("routing", `🗺  ${data.resource_name} → ETA ${data.eta_minutes}min`);
        break;

      default:
        break;
    }
  }, [
    setStats, addIncident, updateIncident, setIncidents, setResources,
    updateResource, addRoute, setAuditLog, addHITLRequest, resolveHITL,
    setPendingHITL, setAgentStatus, setScenario, addNotification, resetAll,
  ]);

  const handleMessage = useCallback((raw: string) => {
    let msg: { event: string; data: AnyData; messages?: AnyData[] };
    try { msg = JSON.parse(raw); } catch { return; }

    // Handle batched messages from backend
    if (msg.event === "batch" && Array.isArray(msg.messages)) {
      msg.messages.forEach((m) => handleEvent(m.event, m.data));
      return;
    }

    handleEvent(msg.event, msg.data);
  }, [handleEvent]);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;
    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      setWsConnected(true);
      // Keep-alive ping
      const ping = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send("ping");
        else clearInterval(ping);
      }, 25_000);
    };

    ws.onmessage = (e) => handleMessage(e.data);

    ws.onclose = () => {
      setWsConnected(false);
      reconnectTimer.current = setTimeout(connect, RECONNECT_DELAY);
    };

    ws.onerror = () => ws.close();
  }, [handleMessage, setWsConnected]);

  useEffect(() => {
    connect();
    startPolling();
    return () => {
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      if (pollTimer.current)      clearInterval(pollTimer.current);
      wsRef.current?.close();
    };
  }, [connect, startPolling]);
}
