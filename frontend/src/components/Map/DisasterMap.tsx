import { useEffect, useRef, useCallback } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useAuroraStore } from "../../store/auroraStore";

const PRIORITY_COLORS: Record<string, string> = {
  P1_CRITICAL: "#ef4444",
  P2_HIGH:     "#f97316",
  P3_MEDIUM:   "#eab308",
  P4_LOW:      "#64748b",
};

const RESOURCE_EMOJI: Record<string, string> = {
  ambulance:          "🚑",
  search_rescue_team: "🦺",
  fire_truck:         "🚒",
  field_hospital:     "🏥",
  helicopter:         "🚁",
  police_unit:        "🚔",
  hazmat_unit:        "☣️",
  water_supply_truck: "🚰",
  emergency_shelter:  "⛺",
  utility_crew:       "🔧",
};

// India bounding box
const INDIA_BOUNDS = { minLat: 6.0, maxLat: 37.0, minLon: 68.0, maxLon: 97.5 };

function inIndia(lat: number, lon: number): boolean {
  return lat >= INDIA_BOUNDS.minLat && lat <= INDIA_BOUNDS.maxLat &&
         lon >= INDIA_BOUNDS.minLon && lon <= INDIA_BOUNDS.maxLon;
}

// Normalize status — handles both enum objects and plain strings
function statusStr(status: unknown): string {
  if (!status) return "";
  const s = String(status);
  // Handle "ResourceStatus.DISPATCHED" format
  return s.includes(".") ? s.split(".").pop()!.toLowerCase() : s.toLowerCase();
}

const DISPATCHED_STATUSES = new Set(["dispatched", "en_route", "on_scene"]);

const CENTER: [number, number] = [23.25, 70.05]; // Kutch, Gujarat

export default function DisasterMap() {
  const mapDivRef     = useRef<HTMLDivElement>(null);
  const mapRef        = useRef<L.Map | null>(null);
  const incidentLayer = useRef<L.LayerGroup | null>(null);
  const resourceLayer = useRef<L.LayerGroup | null>(null);
  const routeLayer    = useRef<L.LayerGroup | null>(null);
  const initDone      = useRef(false);

  const incidents   = useAuroraStore(s => s.incidents);
  const resources   = useAuroraStore(s => s.resources);
  const routes      = useAuroraStore(s => s.routes);
  const setSelected = useAuroraStore(s => s.setSelectedIncident);

  // ── Init map once ─────────────────────────────────────────────────────────
  useEffect(() => {
    if (initDone.current || !mapDivRef.current) return;
    initDone.current = true;

    const map = L.map(mapDivRef.current, {
      center: CENTER, zoom: 8,
      zoomControl: true, attributionControl: false, preferCanvas: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18, updateWhenIdle: true, updateWhenZooming: false,
    }).addTo(map);

    incidentLayer.current = L.layerGroup().addTo(map);
    resourceLayer.current = L.layerGroup().addTo(map);
    routeLayer.current    = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      incidentLayer.current = null;
      resourceLayer.current = null;
      routeLayer.current    = null;
      initDone.current = false;
    };
  }, []);

  // ── Incidents (debounced 400ms) ───────────────────────────────────────────
  const incidentTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const redrawIncidents = useCallback(() => {
    if (!incidentLayer.current) return;
    incidentLayer.current.clearLayers();

    (incidents ?? []).forEach(inc => {
      if (!inc) return;
      const lat = inc.location?.[0];
      const lon = inc.location?.[1];
      if (!lat || !lon || !inIndia(lat, lon)) return;
      if (["resolved", "closed"].includes(statusStr(inc.status))) return;

      const color  = PRIORITY_COLORS[inc.priority ?? "P4_LOW"] ?? "#64748b";
      const radius = inc.priority === "P1_CRITICAL" ? 5000
                   : inc.priority === "P2_HIGH"     ? 3500 : 2000;

      L.circle([lat, lon], { radius, color, fillColor: color, fillOpacity: 0.25, weight: 2 })
        .bindPopup(
          `<div style="font-family:monospace;font-size:11px;min-width:180px">` +
          `<b style="color:${color}">${inc.priority ?? "UNKNOWN"}</b><br/>` +
          `${(inc.type ?? "").replace(/_/g, " ").toUpperCase()}<br/>` +
          `Severity: ${(inc.severity_score ?? 0).toFixed(1)}/10<br/>` +
          `Resources: ${(inc.assigned_resources ?? []).length}</div>`
        )
        .on("click", () => setSelected(inc.id))
        .addTo(incidentLayer.current!);
    });
  }, [incidents, setSelected]);

  useEffect(() => {
    if (incidentTimer.current) clearTimeout(incidentTimer.current);
    incidentTimer.current = setTimeout(redrawIncidents, 400);
    return () => { if (incidentTimer.current) clearTimeout(incidentTimer.current); };
  }, [redrawIncidents]);

  // ── Resources (debounced 500ms) ───────────────────────────────────────────
  const resourceTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const redrawResources = useCallback(() => {
    if (!resourceLayer.current) return;
    resourceLayer.current.clearLayers();

    const dispatched = (resources ?? []).filter(r => {
      if (!r) return false;
      const s = statusStr(r.status);
      return DISPATCHED_STATUSES.has(s);
    });

    dispatched.forEach(res => {
      const lat = res.location?.[0];
      const lon = res.location?.[1];
      if (!lat || !lon || !inIndia(lat, lon)) return;

      const type  = statusStr(res.type);  // normalize type too
      const emoji = RESOURCE_EMOJI[type] ?? RESOURCE_EMOJI[res.type as string] ?? "📍";

      L.marker([lat, lon], {
        icon: L.divIcon({
          html: `<span style="font-size:20px;line-height:1;filter:drop-shadow(0 2px 4px rgba(0,0,0,0.8))">${emoji}</span>`,
          className: "",
          iconSize: [28, 28],
          iconAnchor: [14, 14],
        }),
      })
      .bindTooltip(`${res.name} — ETA ${res.eta_minutes ?? "?"}min`, { direction: "top" })
      .addTo(resourceLayer.current!);
    });
  }, [resources]);

  useEffect(() => {
    if (resourceTimer.current) clearTimeout(resourceTimer.current);
    resourceTimer.current = setTimeout(redrawResources, 500);
    return () => { if (resourceTimer.current) clearTimeout(resourceTimer.current); };
  }, [redrawResources]);

  // ── Routes ────────────────────────────────────────────────────────────────
  useEffect(() => {
    if (!routeLayer.current) return;
    routeLayer.current.clearLayers();

    (routes ?? []).forEach(r => {
      const oLat = r.origin?.[0], oLon = r.origin?.[1];
      const dLat = r.destination?.[0], dLon = r.destination?.[1];
      if (!oLat || !oLon || !dLat || !dLon) return;
      if (!inIndia(oLat, oLon) || !inIndia(dLat, dLon)) return;

      L.polyline([[oLat, oLon], [dLat, dLon]], {
        color: "#0ea5e9", weight: 2, opacity: 0.7, dashArray: "6 4",
      }).addTo(routeLayer.current!);
    });
  }, [routes]);

  return (
    <div className="relative w-full h-full rounded-xl overflow-hidden border border-aurora-border">
      <div ref={mapDivRef} className="w-full h-full" />

      {/* Legend */}
      <div className="absolute bottom-4 left-4 bg-aurora-surface/90 backdrop-blur border border-aurora-border rounded-lg p-2 text-[10px] font-mono z-[1000]">
        <div className="text-aurora-accent mb-1 font-bold uppercase tracking-wide">Legend</div>
        {Object.entries(PRIORITY_COLORS).map(([p, c]) => (
          <div key={p} className="flex items-center gap-1.5 mb-0.5">
            <div className="w-2 h-2 rounded-full" style={{ background: c }} />
            <span className="text-slate-400">{p}</span>
          </div>
        ))}
        <div className="mt-1 pt-1 border-t border-aurora-border">
          {Object.entries(RESOURCE_EMOJI).slice(0, 4).map(([type, emoji]) => (
            <div key={type} className="flex items-center gap-1.5 mb-0.5">
              <span>{emoji}</span>
              <span className="text-slate-400 capitalize">{type.replace(/_/g, " ")}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Location badge */}
      <div className="absolute top-3 left-3 bg-aurora-surface/90 border border-aurora-border rounded-lg px-2 py-1 z-[1000] text-[10px] font-mono text-slate-400">
        🇮🇳 Kutch, Gujarat, India
      </div>

      {/* Live badge */}
      <div className="absolute top-3 right-3 bg-aurora-surface/90 border border-aurora-border rounded-lg px-2 py-1 flex items-center gap-1.5 z-[1000] text-[10px]">
        <div className="w-1.5 h-1.5 rounded-full bg-aurora-red animate-pulse" />
        <span className="text-slate-400 font-mono">LIVE</span>
      </div>
    </div>
  );
}
