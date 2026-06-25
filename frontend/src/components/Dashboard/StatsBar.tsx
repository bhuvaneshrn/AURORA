import { useAuroraStore } from "../../store/auroraStore";

export default function StatsBar() {
  const stats = useAuroraStore((s) => s.stats);
  const wsConnected = useAuroraStore((s) => s.wsConnected);
  const scenarioName = useAuroraStore((s) => s.scenarioName);

  const tiles = [
    { label: "Signals",    value: stats.total_signals,      sub: `${stats.verified_signals} verified`, color: "text-aurora-accent" },
    { label: "Filtered",   value: stats.filtered_signals,   sub: "duplicates/misinfo",                  color: "text-aurora-amber"  },
    { label: "Incidents",  value: stats.total_incidents,    sub: `${stats.critical_incidents} critical`, color: "text-aurora-red"   },
    { label: "Active",     value: stats.active_incidents,   sub: "in progress",                         color: "text-orange-400"   },
    { label: "Deployed",   value: stats.dispatched_resources, sub: `of ${stats.total_resources} total`, color: "text-aurora-green" },
    { label: "Approvals",  value: stats.pending_hitl,       sub: "awaiting",                            color: "text-yellow-400"   },
    { label: "Audit Log",  value: stats.audit_entries,      sub: "entries",                             color: "text-purple-400"   },
  ];

  return (
    <div className="bg-aurora-surface border-b border-aurora-border px-6 py-3">
      {/* Header row */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${wsConnected ? "bg-aurora-green animate-pulse" : "bg-aurora-red"}`} />
            <span className="text-xs text-slate-400 font-mono">
              {wsConnected ? "LIVE" : "DISCONNECTED"}
            </span>
          </div>
          <span className="text-slate-600">|</span>
          <span className="text-xs text-slate-300 font-mono">{scenarioName}</span>
        </div>
        <div className="text-xs text-slate-500 font-mono">
          {new Date().toLocaleTimeString()} UTC
        </div>
      </div>

      {/* Stat tiles */}
      <div className="grid grid-cols-7 gap-4">
        {tiles.map(({ label, value, sub, color }) => (
          <div key={label} className="text-center">
            <div className={`text-2xl font-bold font-mono ${color}`}>
              {value.toLocaleString()}
            </div>
            <div className="text-[10px] text-slate-400 uppercase tracking-wide">{label}</div>
            <div className="text-[9px] text-slate-600">{sub}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
