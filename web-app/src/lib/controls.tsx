import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { Emergency, Evidence, Meta, Mode, Query, Scenario, Strategy } from "./api";

export type Page = "overview" | "siting" | "wards" | "hospitals" | "algorithms" | "capability" | "report" | "assumptions";
export interface Focus { lat: number; lon: number; label: string }
export type Theme = "light" | "dark";

type State = { target_min: number; delay_min: number; busy_pct: number; emergency: Emergency; evidence: Evidence; k: number; mode: Mode; scenario: Scenario; candidate_strategy: Strategy };
interface Ctx {
  meta: Meta;
  q: Query;
  page: Page;
  focus: Focus | null;
  refresh: number;
  theme: Theme;
  setPage: (p: Page) => void;
  set: (patch: Partial<State>) => void;
  setFocus: (f: Focus | null) => void;
  setTheme: (t: Theme) => void;
  bump: () => void;
}
const C = createContext<Ctx | null>(null);

const PAGES: Page[] = ["overview", "siting", "wards", "hospitals", "capability", "algorithms", "report", "assumptions"];
const MODES: Mode[] = ["ambulance_reach", "hospital_access"];
const SCENARIOS: Scenario[] = ["free_flow", "normal", "peak", "measured"];
const STRATS: Strategy[] = ["underserved_population", "equity_weighted", "top_population_nodes", "core_underserved"];

/** Restore state from a shared link such as #/siting?t=10&k=3&s=peak. Unknown values are ignored. */
export function parseHash(hash: string, meta: Meta): { page: Page; state: State } {
  const [path, query = ""] = hash.replace(/^#\/?/, "").split("?");
  const p = new URLSearchParams(query);
  const num = (key: string, allowed: number[], fallback: number) => { const raw = p.get(key); const v = raw === null || raw.trim() === "" ? NaN : Number(raw); return allowed.includes(v) ? v : fallback; };
  const pick = <T extends string>(key: string, allowed: T[], fallback: T): T => (allowed.includes(p.get(key) as T) ? (p.get(key) as T) : fallback);
  return {
    page: PAGES.includes(path as Page) ? (path as Page) : "overview",
    state: {
      target_min: num("t", meta.thresholds_min, meta.default_threshold_min),
      delay_min: num("d", meta.dispatch_delay_options_min, 0),
      busy_pct: num("b", meta.busy_options_pct, 0),
      emergency: pick("e", Object.keys(meta.emergencies) as Emergency[], "cardiac"),
      evidence: pick("v", meta.evidence_levels, meta.default_evidence),
      k: num("k", Array.from({ length: meta.max_k + 1 }, (_, i) => i), 3),
      mode: pick("m", MODES, "ambulance_reach"),
      scenario: pick("s", SCENARIOS.filter((s) => s in meta.traffic_scenarios), meta.default_scenario),
      candidate_strategy: pick("c", STRATS, "underserved_population"),
    },
  };
}
export function toHash(page: Page, st: State): string {
  const p = new URLSearchParams({ t: String(st.target_min), d: String(st.delay_min), b: String(st.busy_pct), e: st.emergency, v: st.evidence, k: String(st.k), m: st.mode, s: st.scenario, c: st.candidate_strategy });
  return `#/${page}?${p}`;
}

export function ControlsProvider({ meta, children }: { meta: Meta; children: ReactNode }) {
  const initial = useMemo(() => parseHash(window.location.hash, meta), [meta]);
  const [st, setSt] = useState<State>(initial.state);
  const [page, setPage] = useState<Page>(initial.page);
  const [focus, setFocus] = useState<Focus | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [theme, setThemeState] = useState<Theme>(() => (localStorage.getItem("gh-theme") === "dark" ? "dark" : "light"));

  // A link pasted into an already-open tab (or back/forward) changes only the hash: re-read it.
  useEffect(() => {
    const onHash = () => { const next = parseHash(window.location.hash, meta); setSt(next.state); setPage(next.page); setFocus(null); };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, [meta]);
  useEffect(() => { document.documentElement.dataset.theme = theme; }, [theme]);
  useEffect(() => { window.history.replaceState(null, "", toHash(page, st)); }, [page, st]);

  const value = useMemo<Ctx>(() => ({
    meta, page, focus, refresh, theme, setPage, setFocus,
    q: { ...st, threshold_min: Math.max(1, st.target_min - st.delay_min) },
    set: (patch) => setSt((prev) => ({ ...prev, ...patch })),
    setTheme: (t) => { localStorage.setItem("gh-theme", t); setThemeState(t); },
    bump: () => setRefresh((n) => n + 1),
  }), [meta, st, page, focus, refresh, theme]);
  return <C.Provider value={value}>{children}</C.Provider>;
}

export function useControls(): Ctx {
  const v = useContext(C);
  if (!v) throw new Error("ControlsProvider missing");
  return v;
}
