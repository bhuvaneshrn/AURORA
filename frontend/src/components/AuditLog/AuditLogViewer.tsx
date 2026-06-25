import { useAuroraStore } from "../../store/auroraStore";

const AGENT_COLORS: Record<string, string> = {
  crisis_commander:   "text-aurora-accent",
  signal_ingestion:   "text-blue-400",
  verification:       "text-purple-400",
  triage:             "text-orange-400",
  resource_allocator: "text-aurora-green",
  routing:            "text-teal-400",
  comms_coordinator:  "text-pink-400",
  medical:            "text-red-400",
  situation_reporter: "text-indigo-400",
  human_operator:     "text-yellow-400",
  system:             "text-slate-400",
};

const ACTION_ICONS: Record<string, string> = {
  signal_received:    "📡",
  signal_verified:    "✅",
  signal_rejected:    "🚫",
  incident_created:   "🆕",
  incident_triaged:   "🏥",
  incident_assigned:  "📌",
  resource_dispatched:"🚑",
  hitl_requested:     "⚠️",
  hitl_approved:      "✅",
  hitl_rejected:      "❌",
  notification_sent:  "📢",
  report_generated:   "📊",
  agent_decision:     "🤖",
};

export default function AuditLogViewer() {
  const auditLog = useAuroraStore((s) => s.auditLog);

  return (
    <div className="bg-aurora-surface border border-aurora-border rounded-xl p-4 flex flex-col h-full">
      <h2 className="text-xs font-bold text-aurora-accent uppercase tracking-widest mb-3 flex-shrink-0">
        Audit Trail
        <span className="ml-2 text-slate-500 font-mono normal-case">
          ({(auditLog ?? []).length} entries)
        </span>
      </h2>

      <div className="overflow-y-auto flex-1 space-y-0.5 font-mono text-[10px]">
        {(auditLog ?? []).length === 0 ? (
          <div className="text-center text-slate-600 mt-8">No audit entries yet</div>
        ) : (
          (auditLog ?? []).map((entry) => (
            <div
              key={entry.id}
              className="flex gap-2 py-1 border-b border-aurora-border/20 items-start"
            >
              <span className="text-slate-600 flex-shrink-0 w-16">
                {new Date(entry.timestamp).toLocaleTimeString()}
              </span>
              <span className="flex-shrink-0">
                {ACTION_ICONS[entry.action] ?? "▸"}
              </span>
              <span className={`flex-shrink-0 w-32 truncate ${AGENT_COLORS[entry.agent] ?? "text-slate-400"}`}>
                {entry.agent}
              </span>
              <span className="text-slate-400 truncate flex-1">
                {entry.details || entry.action}
              </span>
              {entry.approved_by && (
                <span className="text-aurora-green flex-shrink-0">
                  ✓ {entry.approved_by}
                </span>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
