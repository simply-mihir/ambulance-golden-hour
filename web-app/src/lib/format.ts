export const int = (n: number): string => Math.round(n).toLocaleString("en-IN");
export const lakh = (n: number): string => `${(n / 1e5).toFixed(n >= 1e7 ? 0 : 1)}`;
export const pct = (n: number, d = 1): string => `${n.toFixed(d)}%`;
export const clamp = (n: number, lo: number, hi: number): number => Math.min(hi, Math.max(lo, n));

/** OSM names are community-edited text; escape before putting them into Leaflet's HTML tooltips. */
export const esc = (v: string): string =>
  v.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
