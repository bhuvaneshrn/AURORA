import { useAuroraStore } from "../../store/auroraStore";

const EVENT_STYLE: Record<string, string> = {
  signal:   "text-aurora-accent",
  filter:   "text-aurora-amber",
  incident: "text-aurora-red",
  resource: "text-aurora-green",
  hitl:     "text-yellow-400",
  comms:    "text-purple-400",
  report:   "text-blue-400",
  routing:  "text-teal-400",
  medical:  "text-pink-400",
  pipeline: "text-slate-300",
  scenario: "text-aurora-accent font-bold",
  system:   "text-slate-400",
};

export default function NotificationFeed() {
  const notifications = useAuroraStore((s) => s.notifications);

  return (
    <div className="bg-aurora-surface border border-aurora-border rounded-xl p-4 flex flex-col h-full">
      <h2 className="text-xs font-bold text-aurora-accent uppercase tracking-widest mb-3 flex-shrink-0">
        Live Event Feed
      </h2>

      <div className="overflow-y-auto flex-1 font-mono text-[10px] space-y-0.5">
        {(notifications ?? []).length === 0 ? (
          <div className="text-center text-slate-600 mt-8">Waiting for events...</div>
        ) : (
          (notifications ?? []).map((n, i) => (
            <div key={i} className="flex gap-2 py-0.5 border-b border-aurora-border/30">
              <span className="text-slate-600 flex-shrink-0 w-16">{n.time}</span>
              <span className={EVENT_STYLE[n.event] ?? "text-slate-400"}>
                {n.message}
              </span>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
