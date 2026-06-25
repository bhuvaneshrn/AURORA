import { useAuroraStore } from "../../store/auroraStore";

const AGENTS = [
  { key: "signal_ingestion",   label: "Signal Ingestion",   icon: "📡" },
  { key: "verification",       label: "Verification",       icon: "🔍" },
  { key: "triage",             label: "Triage",             icon: "🏥" },
  { key: "resource_allocator", label: "Resource Allocator", icon: "🚑" },
  { key: "routing",            label: "Routing",            icon: "🗺" },
  { key: "comms_coordinator",  label: "Comms Coordinator",  icon: "📢" },
  { key: "medical",            label: "Medical",            icon: "💊" },
  { key: "situation_reporter", label: "Situation Reporter", icon: "📊" },
];

const STATUS_STYLES: Record<string, string> = {
  running:   "bg-aurora-accent/20 text-aurora-accent border-aurora-accent/40 animate-pulse",
  completed: "bg-aurora-green/20 text-aurora-green border-aurora-green/40",
  error:     "bg-aurora-red/20   text-aurora-red   border-aurora-red/40",
  idle:      "bg-aurora-card     text-slate-500    border-aurora-border",
};

const STATUS_DOT: Record<string, string> = {
  running:   "bg-aurora-accent animate-ping",
  completed: "bg-aurora-green",
  error:     "bg-aurora-red",
  idle:      "bg-slate-600",
};

export default function AgentPanel() {
  const agentStatuses = useAuroraStore((s) => s.agentStatuses);

  return (
    <div className="bg-aurora-surface border border-aurora-border rounded-xl p-4">
      <h2 className="text-xs font-bold text-aurora-accent uppercase tracking-widest mb-3">
        Agent Roster
      </h2>

      <div className="space-y-2">
        {AGENTS.map(({ key, label, icon }) => {
          const status = agentStatuses[key]?.status ?? "idle";
          const count  = agentStatuses[key]?.count;

          return (
            <div
              key={key}
              className={`flex items-center justify-between px-3 py-2 rounded-lg border text-xs transition-all duration-300 ${STATUS_STYLES[status]}`}
            >
              <div className="flex items-center gap-2">
                <span className="relative flex h-2 w-2">
                  <span className={`absolute inline-flex h-full w-full rounded-full opacity-75 ${STATUS_DOT[status]}`} />
                  <span className={`relative inline-flex h-2 w-2 rounded-full ${STATUS_DOT[status].replace(" animate-ping", "")}`} />
                </span>
                <span>{icon}</span>
                <span className="font-medium">{label}</span>
              </div>

              <div className="flex items-center gap-2">
                {count !== undefined && (
                  <span className="text-slate-400">×{count}</span>
                )}
                <span className="capitalize font-mono text-[10px]">{status}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
