const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) throw new Error(`GET ${path} → ${r.status}`);
  return r.json();
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(`POST ${path} → ${r.status}`);
  return r.json();
}

export const api = {
  getStats:       ()          => get("/api/stats"),
  getDashboard:   ()          => get("/api/dashboard"),
  getIncidents:   (limit=100) => get(`/api/incidents?limit=${limit}`),
  getResources:   ()          => get("/api/resources"),
  getAudit:       (limit=200) => get(`/api/audit?limit=${limit}`),
  getPendingHITL: ()          => get("/api/hitl/pending"),

  resolveHITL: (id: string, approved: boolean, operator = "operator") =>
    post(`/api/hitl/${id}/resolve`, { approved, operator }),

  injectSignals: (signals: unknown[]) =>
    post("/api/signals/inject", { signals }),

  activateScenario: (name: string, signals: unknown[]) =>
    post("/api/scenario/activate", { name, signals }),

  resetScenario: () => post("/api/scenario/reset"),
};
