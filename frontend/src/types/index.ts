// ── Enums ──────────────────────────────────────────────────────────────────

export type SignalType =
  | "seismic_event" | "structural_collapse" | "trapped_persons" | "fire"
  | "gas_leak" | "road_blocked" | "power_outage" | "hospital_capacity"
  | "water_main_break" | "aftershock" | "medical_emergency"
  | "evacuation_needed" | "flood" | "unknown";

export type SignalSource =
  | "noaa_seismic" | "usgs_api" | "fema_feed" | "emergency_call"
  | "official_feed" | "sensor_network" | "utility_sensor"
  | "social_media" | "field_report" | "hospital_system";

export type IncidentStatus =
  | "reported" | "verified" | "triaged" | "assigned" | "responding" | "resolved" | "closed";

export type IncidentPriority = "P1_CRITICAL" | "P2_HIGH" | "P3_MEDIUM" | "P4_LOW";

export type ResourceType =
  | "ambulance" | "search_rescue_team" | "fire_truck" | "field_hospital"
  | "water_supply_truck" | "emergency_shelter" | "helicopter"
  | "hazmat_unit" | "police_unit" | "utility_crew";

export type ResourceStatus =
  | "available" | "dispatched" | "en_route" | "on_scene" | "returning" | "unavailable";

export type AgentName =
  | "signal_ingestion" | "verification" | "triage" | "resource_allocator"
  | "routing" | "comms_coordinator" | "medical" | "situation_reporter"
  | "crisis_commander";

export type HITLTier = "tier1_auto" | "tier2_approve" | "tier3_escalate";

// ── Data models ────────────────────────────────────────────────────────────

export interface CrisisSignal {
  id: string;
  type: SignalType;
  source: SignalSource;
  severity: number;
  location: [number, number];
  timestamp: string;
  details?: string;
  verified: boolean;
  credibility_score: number;
  is_duplicate: boolean;
  affected_count?: number;
}

export interface Incident {
  id: string;
  type: string;
  status: IncidentStatus;
  priority: IncidentPriority;
  location: [number, number];
  severity_score: number;
  affected_count?: number;
  description: string;
  source_signal_ids: string[];
  assigned_resources: string[];
  created_at: string;
  updated_at: string;
  triage_notes?: string;
}

export interface Resource {
  id: string;
  type: ResourceType;
  name: string;
  status: ResourceStatus;
  location: [number, number];
  capacity: number;
  current_incident_id?: string;
  eta_minutes?: number;
}

export interface AuditEntry {
  id: string;
  timestamp: string;
  agent: string;
  action: string;
  incident_id?: string;
  resource_id?: string;
  signal_id?: string;
  details?: string;
  approved_by?: string;
}

export interface HITLRequest {
  id: string;
  tier: HITLTier;
  requesting_agent: string;
  action_type: string;
  action_description: string;
  reasoning: string;
  incident_id?: string;
  resource_ids: string[];
  estimated_impact?: string;
  urgency_seconds?: number;
  created_at: string;
  resolved_at?: string;
  resolved_by?: string;
  resolution?: string;
}

export interface Stats {
  total_signals: number;
  verified_signals: number;
  filtered_signals: number;
  total_incidents: number;
  active_incidents: number;
  critical_incidents: number;
  total_resources: number;
  available_resources: number;
  dispatched_resources: number;
  pending_hitl: number;
  audit_entries: number;
}

export interface AgentStatus {
  agent: AgentName;
  status: "idle" | "running" | "completed" | "error";
  count?: number;
  [key: string]: unknown;
}

export interface Route {
  resource_id: string;
  resource_name: string;
  resource_type: string;
  origin: [number, number];
  destination: [number, number];
  distance_km: number;
  eta_minutes: number;
  waypoints: [number, number][];
}

// ── WebSocket event payload ────────────────────────────────────────────────

export interface WSMessage {
  event: string;
  data: unknown;
  ts: string;
}
