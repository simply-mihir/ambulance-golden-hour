import L from "leaflet";
import { memo, useEffect, useRef } from "react";
import type { Cell, HospitalPin, Site } from "../lib/api";
import type { Focus } from "../lib/controls";
import { esc } from "../lib/format";

const groups = new Map<string, Set<L.Map>>();
let syncing = false;

interface Props {
  /** Maps sharing a group name pan and zoom together (before/after view). */
  syncGroup?: string;
  cells: Cell[];
  hospitals: HospitalPin[];
  sites: Site[];
  threshold: number;
  center: [number, number];
  focus: Focus | null;
  route?: [number, number][] | null;
  onPick?: (lat: number, lon: number) => void;
  highlightSite?: number | null;
  zoom?: number;
  className?: string;
}

const PIN = `<svg width="26" height="34" viewBox="0 0 26 34" xmlns="http://www.w3.org/2000/svg"><path d="M13 1C6.4 1 1.5 6 1.5 12.4c0 8.4 11.5 20.1 11.5 20.1S24.5 20.8 24.5 12.4C24.5 6 19.6 1 13 1Z" fill="#151312" stroke="#f3f2f1" stroke-width="1.6"/><circle cx="13" cy="12.4" r="4.2" fill="#f3f2f1"/></svg>`;

function siteIcon(rank: number, active: boolean): L.DivIcon {
  return L.divIcon({
    className: "",
    iconSize: [34, 34],
    iconAnchor: [17, 17],
    html: `<div class="pin-pulse" style="position:relative;width:34px;height:34px;border-radius:999px;background:#e0474f;color:#fff;display:grid;place-items:center;font:600 13px var(--font-mono);border:2px solid #fff;box-shadow:0 8px 18px -6px rgba(82,27,26,.8);transform:scale(${active ? 1.25 : 1});transition:transform .3s">${rank}</div>`,
  });
}

export const CoverageMap = memo(function CoverageMap({ cells, hospitals, sites, threshold, center, focus, route, onPick, highlightSite, zoom = 10, className = "", syncGroup }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const layers = useRef<Record<"cells" | "hospitals" | "sites" | "route" | "focus", L.LayerGroup> | null>(null);
  const fitted = useRef(false);
  const pickRef = useRef(onPick);
  pickRef.current = onPick;

  useEffect(() => {
    if (!host.current) return;
    const m = L.map(host.current, { zoomControl: false, preferCanvas: true, scrollWheelZoom: true, attributionControl: true }).setView(center, zoom);
    L.control.zoom({ position: "bottomright" }).addTo(m);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "&copy; OpenStreetMap contributors" }).addTo(m);
    m.on("click", (e: L.LeafletMouseEvent) => pickRef.current?.(e.latlng.lat, e.latlng.lng));
    layers.current = {
      cells: L.layerGroup().addTo(m), hospitals: L.layerGroup().addTo(m), sites: L.layerGroup().addTo(m),
      route: L.layerGroup().addTo(m), focus: L.layerGroup().addTo(m),
    };
    map.current = m;
    if (syncGroup) {
      const set = groups.get(syncGroup) ?? new Set<L.Map>();
      set.add(m);
      groups.set(syncGroup, set);
      m.on("move", () => {
        if (syncing) return;
        syncing = true;
        for (const other of set) if (other !== m) other.setView(m.getCenter(), m.getZoom(), { animate: false });
        syncing = false;
      });
    }
    return () => { if (syncGroup) groups.get(syncGroup)?.delete(m); m.remove(); map.current = null; layers.current = null; fitted.current = false; };
    // The map is created once; data effects below update its layers.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const l = layers.current;
    if (!l || !map.current) return;
    l.cells.clearLayers();
    const late = cells.filter((c) => !c.reachable || c.travel_time_min > threshold);
    const ok = cells.filter((c) => c.reachable && c.travel_time_min <= threshold);
    for (const c of ok) {
      L.circleMarker([c.lat, c.lon], { radius: 2.4, stroke: false, fillColor: "#151312", fillOpacity: 0.28, interactive: false }).addTo(l.cells);
    }
    for (const c of late) {
      const r = 6 + Math.sqrt(c.population) / 9;
      L.circleMarker([c.lat, c.lon], { radius: r, stroke: false, fillColor: "#e0474f", fillOpacity: 0.26 }).addTo(l.cells)
        .bindTooltip(`${esc(c.ward)}<br>${c.population.toLocaleString("en-IN")} people, ${c.reachable ? `${c.travel_time_min.toFixed(1)} min` : "no road route"}`, { className: "gh-tip", direction: "top" });
      L.circleMarker([c.lat, c.lon], { radius: Math.max(2.5, r / 3), stroke: false, fillColor: "#e0474f", fillOpacity: 0.7, interactive: false }).addTo(l.cells);
    }
    if (!fitted.current && cells.length) {
      const b = L.latLngBounds(cells.map((c) => [c.lat, c.lon] as [number, number]));
      map.current.fitBounds(b.pad(-0.05), { animate: false });
      fitted.current = true;
    }
  }, [cells, threshold]);

  useEffect(() => {
    const l = layers.current;
    if (!l) return;
    l.hospitals.clearLayers();
    for (const h of hospitals) {
      L.marker([h.lat, h.lon], { icon: L.divIcon({ className: "", html: PIN, iconSize: [18, 24], iconAnchor: [9, 24] }) })
        .addTo(l.hospitals).bindTooltip(esc(h.name), { className: "gh-tip", direction: "top", offset: [0, -20] });
    }
  }, [hospitals]);

  useEffect(() => {
    const l = layers.current;
    if (!l) return;
    l.sites.clearLayers();
    for (const s of sites) {
      L.marker([s.lat, s.lon], { icon: siteIcon(s.rank, highlightSite === s.rank), zIndexOffset: 1000 })
        .addTo(l.sites)
        .bindTooltip(`Station ${s.rank}: ${esc(s.ward)}<br>+${s.marginal_population_gain.toLocaleString("en-IN")} people`, { className: "gh-tip", direction: "top", offset: [0, -16] });
    }
  }, [sites, highlightSite]);

  useEffect(() => {
    const l = layers.current;
    if (!l || !map.current) return;
    l.route.clearLayers();
    if (route && route.length > 1) {
      const line = L.polyline(route, { color: "#151312", weight: 6, opacity: 0.9 }).addTo(l.route);
      L.polyline(route, { color: "#e0474f", weight: 3 }).addTo(l.route);
      map.current.fitBounds(line.getBounds().pad(0.3), { maxZoom: 14 });
    }
  }, [route]);

  useEffect(() => {
    const l = layers.current;
    if (!l || !map.current || !focus) return;
    l.focus.clearLayers();
    L.circleMarker([focus.lat, focus.lon], { radius: 22, color: "#151312", weight: 2, fillColor: "#e0474f", fillOpacity: 0.18 })
      .addTo(l.focus).bindTooltip(esc(focus.label), { className: "gh-tip", permanent: true, direction: "top", offset: [0, -14] });
    map.current.flyTo([focus.lat, focus.lon], 13, { duration: 1.1 });
  }, [focus]);

  return <div ref={host} className={`map-wash ${className}`} />;
});
