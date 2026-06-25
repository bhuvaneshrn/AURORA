import { useState } from "react";
import { useWebSocket } from "./hooks/useWebSocket";
import { api } from "./hooks/useApi";
import { useAuroraStore } from "./store/auroraStore";
import StatsBar from "./components/Dashboard/StatsBar";
import AgentPanel from "./components/AgentPanel/AgentPanel";
import IncidentQueue from "./components/Dashboard/IncidentQueue";
import HITLPanel from "./components/HITL/HITLPanel";
import NotificationFeed from "./components/Dashboard/NotificationFeed";
import AuditLogViewer from "./components/AuditLog/AuditLogViewer";
import DisasterMap from "./components/Map/DisasterMap";

type Tab = "map" | "audit";

export default function App() {
  useWebSocket();

  const [activeTab, setActiveTab] = useState<Tab>("map");
  const [resetting, setResetting] = useState(false);
  const resetAll = useAuroraStore((s) => s.resetAll);
  const pendingCount = useAuroraStore((s) => s.pendingHITL.filter(h => !h.resolution).length);

  const handleReset = async () => {
    setResetting(true);
    try {
      await api.resetScenario();
      resetAll();
    } catch (e) {
      console.error(e);
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="flex flex-col h-screen bg-aurora-bg text-slate-200 overflow-hidden">
      <header className="flex items-center justify-between px-6 py-3 bg-aurora-surface border-b border-aurora-border flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-aurora-accent/20 border border-aurora-accent/40 flex items-center justify-center text-lg">🌍</div>
          <div>
            <h1 className="text-sm font-bold text-white tracking-wide">AURORA</h1>
            <p className="text-[10px] text-slate-500">Agentic Disaster Response Coordinator</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex bg-aurora-bg rounded-lg p-0.5 border border-aurora-border">
            {(["map", "audit"] as Tab[]).map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={`px-3 py-1 rounded-md text-xs font-medium transition-all ${
                  activeTab === tab ? "bg-aurora-accent text-white" : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {tab === "map" ? "🗺 Live Map" : "📋 Audit Trail"}
              </button>
            ))}
          </div>
          <button
            onClick={handleReset}
            disabled={resetting}
            className="px-3 py-1 rounded-lg bg-aurora-card border border-aurora-border text-xs text-slate-400 hover:text-slate-200 transition disabled:opacity-50"
          >
            {resetting ? "Resetting..." : "↺ Reset"}
          </button>
        </div>
      </header>

      <StatsBar />

      <div className="flex flex-1 overflow-hidden">
        <div className="w-64 flex-shrink-0 flex flex-col gap-3 p-3 overflow-y-auto border-r border-aurora-border">
          <AgentPanel />
          <NotificationFeed />
        </div>

        <div className="flex-1 p-3 overflow-hidden">
          {activeTab === "map" ? <DisasterMap /> : <AuditLogViewer />}
        </div>

        <div className="w-72 flex-shrink-0 flex flex-col gap-3 p-3 overflow-y-auto border-l border-aurora-border">
          <div className="relative">
            {pendingCount > 0 && (
              <div className="absolute -top-1 -right-1 w-5 h-5 bg-aurora-red rounded-full flex items-center justify-center text-[10px] font-bold text-white z-10 animate-pulse">
                {pendingCount}
              </div>
            )}
            <div className="h-72"><HITLPanel /></div>
          </div>
          <div className="flex-1 min-h-0"><IncidentQueue /></div>
        </div>
      </div>
    </div>
  );
}
