import { useState } from "react";
import { useAuroraStore } from "../../store/auroraStore";
import { api } from "../../hooks/useApi";
import type { HITLRequest } from "../../types";

const TIER_CONFIG = {
  tier1_auto:     { label: "TIER 1 — AUTO",     color: "text-aurora-green", border: "border-aurora-green/40", bg: "bg-aurora-green/10" },
  tier2_approve:  { label: "TIER 2 — APPROVAL", color: "text-aurora-amber", border: "border-aurora-amber/40", bg: "bg-aurora-amber/10" },
  tier3_escalate: { label: "TIER 3 — ESCALATE", color: "text-aurora-red",   border: "border-aurora-red/40",   bg: "bg-aurora-red/10"   },
};

function HITLCard({ request, onResolved }: { request: HITLRequest; onResolved: () => void }) {
  const [loading, setLoading] = useState(false);
  const resolveHITL = useAuroraStore((s) => s.resolveHITL);
  const cfg = TIER_CONFIG[request.tier] ?? TIER_CONFIG.tier2_approve;

  // Safe accessors
  const resourceIds   = request.resource_ids ?? [];
  const reasoning     = request.reasoning ?? "No reasoning provided";
  const description   = request.action_description ?? "No description";
  const impact        = request.estimated_impact;
  const tier          = request.tier ?? "tier2_approve";
  const resolution    = request.resolution;

  const resolve = async (approved: boolean) => {
    setLoading(true);
    try {
      await api.resolveHITL(request.id, approved, "operator");
      resolveHITL(request.id, approved ? "approved" : "rejected");
      onResolved();
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={`border rounded-xl p-4 mb-3 ${cfg.border} ${cfg.bg}`}>
      {/* Header */}
      <div className="flex items-center justify-between mb-2">
        <span className={`text-[10px] font-bold font-mono ${cfg.color} border ${cfg.border} px-2 py-0.5 rounded`}>
          {cfg.label}
        </span>
        <span className="text-[10px] text-slate-500 font-mono">
          {request.created_at ? new Date(request.created_at).toLocaleTimeString() : ""}
        </span>
      </div>

      {/* Action */}
      <p className="text-sm text-slate-200 font-medium mb-2">{description}</p>

      {/* Reasoning */}
      <div className="bg-aurora-bg/60 rounded-lg p-2 mb-3">
        <p className="text-[11px] text-slate-400 leading-relaxed">
          <span className="text-slate-500 uppercase text-[9px] tracking-wide mr-1">AI Reasoning:</span>
          {reasoning}
        </p>
      </div>

      {/* Impact */}
      {impact && (
        <div className="text-[11px] text-aurora-accent mb-3">📍 {impact}</div>
      )}

      {/* Resource count */}
      {resourceIds.length > 0 && (
        <div className="text-[10px] text-slate-500 mb-3">
          {resourceIds.length} resource(s) pending dispatch
        </div>
      )}

      {/* Buttons */}
      {tier !== "tier1_auto" && !resolution && (
        <div className="flex gap-2">
          <button
            onClick={() => resolve(true)}
            disabled={loading}
            className="flex-1 py-2 rounded-lg bg-aurora-green/20 text-aurora-green border border-aurora-green/40 text-xs font-bold hover:bg-aurora-green/30 transition disabled:opacity-50"
          >
            {loading ? "..." : "✓ APPROVE"}
          </button>
          <button
            onClick={() => resolve(false)}
            disabled={loading}
            className="flex-1 py-2 rounded-lg bg-aurora-red/20 text-aurora-red border border-aurora-red/40 text-xs font-bold hover:bg-aurora-red/30 transition disabled:opacity-50"
          >
            {loading ? "..." : "✗ REJECT"}
          </button>
        </div>
      )}

      {resolution && (
        <div className={`text-center text-xs font-bold py-1 rounded ${
          resolution === "approved"
            ? "text-aurora-green bg-aurora-green/10"
            : "text-aurora-red bg-aurora-red/10"
        }`}>
          {resolution === "approved" ? "✓ APPROVED" : "✗ REJECTED"}
        </div>
      )}
    </div>
  );
}

export default function HITLPanel() {
  const pendingHITL   = useAuroraStore((s) => s.pendingHITL);
  const setPendingHITL = useAuroraStore((s) => s.setPendingHITL);

  const pending = (pendingHITL ?? []).filter((h) => h && !h.resolution);

  return (
    <div className="bg-aurora-surface border border-aurora-border rounded-xl p-4 flex flex-col h-full">
      <h2 className="text-xs font-bold text-aurora-accent uppercase tracking-widest mb-3 flex-shrink-0 flex items-center gap-2">
        Human Approval Gate
        {pending.length > 0 && (
          <span className="bg-aurora-amber/20 text-aurora-amber border border-aurora-amber/40 text-[10px] px-1.5 py-0.5 rounded font-mono animate-pulse">
            {pending.length} PENDING
          </span>
        )}
      </h2>

      <div className="overflow-y-auto flex-1">
        {pending.length === 0 ? (
          <div className="text-center text-slate-600 text-xs mt-8">
            <div className="text-2xl mb-2">✅</div>
            No pending approvals
          </div>
        ) : (
          pending.map((req) => (
            <HITLCard
              key={req.id}
              request={req}
              onResolved={() => setPendingHITL(pendingHITL.filter((h) => h.id !== req.id))}
            />
          ))
        )}
      </div>
    </div>
  );
}
