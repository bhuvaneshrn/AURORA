import { create } from "zustand";
import type {
  Incident, Resource, AuditEntry,
  HITLRequest, Stats, AgentStatus, Route,
} from "../types";

interface Notification {
  time: string;
  event: string;
  message: string;
}

interface AuroraState {
  incidents:       Incident[];
  resources:       Resource[];
  auditLog:        AuditEntry[];
  pendingHITL:     HITLRequest[];
  routes:          Route[];
  stats:           Stats;
  agentStatuses:   Record<string, AgentStatus>;
  scenarioName:    string;
  scenarioActive:  boolean;
  selectedIncident: string | null;
  wsConnected:     boolean;
  notifications:   Notification[];

  setStats:          (s: Stats) => void;
  addIncident:       (i: Incident) => void;
  updateIncident:    (i: Incident) => void;
  setIncidents:      (list: Incident[]) => void;
  updateResource:    (r: Resource) => void;
  setResources:      (list: Resource[]) => void;
  addRoute:          (r: Route) => void;
  setAuditLog:       (log: AuditEntry[]) => void;
  addHITLRequest:    (h: HITLRequest) => void;
  resolveHITL:       (id: string, resolution: string) => void;
  setPendingHITL:    (list: HITLRequest[]) => void;
  setAgentStatus:    (s: AgentStatus) => void;
  setWsConnected:    (v: boolean) => void;
  setScenario:       (name: string, active: boolean) => void;
  setSelectedIncident: (id: string | null) => void;
  addNotification:   (event: string, message: string) => void;
  resetAll:          () => void;
}

const DEFAULT_STATS: Stats = {
  total_signals: 0, verified_signals: 0, filtered_signals: 0,
  total_incidents: 0, active_incidents: 0, critical_incidents: 0,
  total_resources: 0, available_resources: 0, dispatched_resources: 0,
  pending_hitl: 0, audit_entries: 0,
};

export const useAuroraStore = create<AuroraState>((set) => ({
  incidents:       [],
  resources:       [],
  auditLog:        [],
  pendingHITL:     [],
  routes:          [],
  stats:           DEFAULT_STATS,
  agentStatuses:   {},
  scenarioName:    "Standby",
  scenarioActive:  false,
  selectedIncident: null,
  wsConnected:     false,
  notifications:   [],

  setStats: (s) => set({ stats: s }),

  addIncident: (i) => set(st => ({
    incidents: st.incidents.some(x => x.id === i.id)
      ? st.incidents.map(x => x.id === i.id ? i : x)
      : [i, ...st.incidents],
  })),

  updateIncident: (i) => set(st => ({
    incidents: st.incidents.map(x => x.id === i.id ? i : x),
  })),

  setIncidents: (list) => set({ incidents: list }),

  updateResource: (r) => set(st => ({
    resources: st.resources.map(x => x.id === r.id ? r : x),
  })),

  setResources: (list) => set({ resources: list }),

  addRoute: (r) => set(st => ({
    routes: [...st.routes.filter(x => x.resource_id !== r.resource_id), r].slice(0, 50),
  })),

  setAuditLog: (log) => set({ auditLog: log }),

  addHITLRequest: (h) => set(st => ({
    pendingHITL: st.pendingHITL.some(x => x.id === h.id)
      ? st.pendingHITL
      : [h, ...st.pendingHITL],
  })),

  resolveHITL: (id, resolution) => set(st => ({
    pendingHITL: st.pendingHITL
      .map(h => h.id === id ? { ...h, resolution } : h)
      .filter(h => !h.resolution),
  })),

  setPendingHITL: (list) => set({ pendingHITL: list }),

  setAgentStatus: (s) => set(st => ({
    agentStatuses: { ...st.agentStatuses, [s.agent]: s },
  })),

  setWsConnected: (v) => set({ wsConnected: v }),

  setScenario: (name, active) => set({ scenarioName: name, scenarioActive: active }),

  setSelectedIncident: (id) => set({ selectedIncident: id }),

  // Keep only last 30 notifications to prevent memory growth
  addNotification: (event, message) => set(st => ({
    notifications: [
      { time: new Date().toLocaleTimeString(), event, message },
      ...st.notifications,
    ].slice(0, 30),
  })),

  resetAll: () => set({
    incidents: [], resources: [], auditLog: [],
    pendingHITL: [], routes: [], stats: DEFAULT_STATS,
    agentStatuses: {}, scenarioName: "Standby",
    scenarioActive: false, selectedIncident: null, notifications: [],
  }),
}));
