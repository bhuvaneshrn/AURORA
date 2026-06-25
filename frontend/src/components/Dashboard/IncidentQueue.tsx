import { useAuroraStore } from "../../store/auroraStore";
import type { Incident } from "../../types";

const PRIORITY_CONFIG = {
  P1_CRITICAL: { label: "P1", bg: "bg-red-500/20",    border: "border-red-500/50",   text: "text-red-400"    },
  P2_HIGH:     { label: "P2", bg: "bg-orange-500/20", border: "border-orange-500/50",text: "text-orange-400" },
  P3_MEDIUM:   { label: "P3", bg: "bg-yellow-500/20", border: "border-yellow-500/50",text: "text-yellow-400" },
  P4_LOW:      { label: "P4", bg: "bg-slate-500/20",  border: "border-slate-500/50", text: "text-slate-400"  },
};

const TYPE_ICONS: Record<string, string> = {
  structural_collapse: "🏚", trapped_persons: "🆘", fire: "🔥",
  gas_leak: "⚠️", road_blocked: "🚧", power_outage: "⚡",
  hospital_capacity: "🏥", seismic_event: "🌍", medical_emergency: "🚑",
  evacuation_needed: "🚨", flood: "🌊", water_main_break: "💧",
  aftershock: "📳", unknown: "❓",
};

function IncidentCard({ incident, selected, onClick }: {
  incident: Incident;
  selected: boolean;
  onClick: () => void;
}) {
  const cfg = PRIORITY_CONFIG[incident.priority] ?? PRIORITY_CONFIG.P4_LOW;

  // Safe accessors — guard every field that could be undefined
  const resources   = incident.assigned_resources ?? [];
  const location    = incident.location ?? [0, 0];
  const severity    = incident.severity_score ?? 0;
  const status      = incident.status ?? "unknown";
  const type        = incident.type ?? "unknown";

  return (
    <div
      onClick={onClick}
      className={`
        px-3 py-2 rounded-lg border cursor-pointer transition-all duration-200 mb-1
        ${cfg.bg} ${cfg.border}
        ${selected ? "ring-1 ring-aurora-accent" : "hover:brightness-125"}
      `}
    >
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-2">
          <span className={`text-[10px] font-bold font-mono px-1.5 py-0.5 rounded ${cfg.text} border ${cfg.border}`}>
            {cfg.label}
          </span>
          <span className="text-xs">{TYPE_ICONS[type] ?? "❓"}</span>
          <span className="text-xs text-slate-300 capitalize">
            {type.replace(/_/g, " ")}
          </span>
        </div>
        <span className={`text-xs font-mono font-bold ${cfg.text}`}>
          {severity.toFixed(1)}
        </span>
      </div>

      <div className="flex items-center justify-between text-[10px] text-slate-500">
        <span className="font-mono">
          {(location[0] ?? 0).toFixed(3)}°N, {(location[1] ?? 0).toFixed(3)}°E
        </span>
        <span className="capitalize">{status.replace(/_/g, " ")}</span>
      </div>

      {resources.length > 0 && (
        <div className="mt-1 text-[10px] text-aurora-green">
          ✓ {resources.length} resource(s) assigned
        </div>
      )}
    </div>
  );
}

export default function IncidentQueue() {
  const incidents   = useAuroraStore((s) => s.incidents);
  const selected    = useAuroraStore((s) => s.selectedIncident);
  const setSelected = useAuroraStore((s) => s.setSelectedIncident);

  const active = (incidents ?? [])
    .filter((i) => i && !["resolved", "closed"].includes(i.status ?? ""))
    .sort((a, b) => {
      const order: Record<string, number> = { P1_CRITICAL: 0, P2_HIGH: 1, P3_MEDIUM: 2, P4_LOW: 3 };
      const pa = order[a.priority ?? "P4_LOW"] ?? 4;
      const pb = order[b.priority ?? "P4_LOW"] ?? 4;
      return pa !== pb ? pa - pb : (b.severity_score ?? 0) - (a.severity_score ?? 0);
    });

  return (
    <div className="bg-aurora-surface border border-aurora-border rounded-xl p-4 flex flex-col h-full">
      <h2 className="text-xs font-bold text-aurora-accent uppercase tracking-widest mb-3 flex-shrink-0">
        Incident Queue
        {active.length > 0 && (
          <span className="ml-2 bg-aurora-red/20 text-aurora-red border border-aurora-red/40 text-[10px] px-1.5 py-0.5 rounded font-mono">
            {active.length}
          </span>
        )}
      </h2>

      <div className="overflow-y-auto flex-1">
        {active.length === 0 ? (
          <div className="text-center text-slate-600 text-xs mt-8">
            No active incidents
          </div>
        ) : (
          active.map((inc) => (
            <IncidentCard
              key={inc.id}
              incident={inc}
              selected={selected === inc.id}
              onClick={() => setSelected(selected === inc.id ? null : inc.id)}
            />
          ))
        )}
      </div>
    </div>
  );
}
