import { useEffect, useRef, useState, useSyncExternalStore } from "react";

export type Mode = "ambulance_reach" | "hospital_access";
export type Scenario = "free_flow" | "normal" | "peak" | "measured";
export type Emergency = "general" | "trauma" | "cardiac" | "stroke" | "obstetric" | "paediatric" | "neonatal" | "burns";
export type Evidence = "confirmed" | "tagged" | "name" | "probable";
export type Strategy = "underserved_population" | "equity_weighted" | "top_population_nodes" | "core_underserved";

export interface Query {
  /** Travel budget sent to the API: the target minus any dispatch delay. */
  threshold_min: number;
  /** Golden-hour target and call-handling delay chosen by the user. */
  target_min: number;
  delay_min: number;
  /** Share of the time each ambulance base is busy (0-50), for the availability estimate. */
  busy_pct: number;
  emergency: Emergency;
  evidence: Evidence;
  k: number;
  mode: Mode;
  scenario: Scenario;
  candidate_strategy: Strategy;
}

export interface Meta {
  city: string;
  center: [number, number];
  thresholds_min: number[];
  default_threshold_min: number;
  default_scenario: Scenario;
  max_k: number;
  dispatch_delay_options_min: number[];
  busy_options_pct: number[];
  emergencies: Record<Emergency, string>;
  evidence_levels: Evidence[];
  default_evidence: Evidence;
  capacity_known: boolean;
  traffic_calibration: { multiplier: number; p25: number; p75: number; trips_used: number; source: string; note?: string } | null;
  core_radius_m: number;
  traffic_scenarios: Record<Scenario, number>;
  data_quality: Record<string, unknown> & { population_represented: number; population_not_in_network?: number };
  graph_stats: { nodes: number; edges: number; hospitals: number; wards: number };
}
export interface Overview {
  availability: { busy_pct: number; expected_covered_pct: number; baseline_expected_covered_pct: number; note: string } | null;
  core: { radius_km: number; population: number; covered_pct: number; baseline_covered_pct: number };
  mode_note: string;
  population_total: number;
  population_covered: number;
  population_covered_pct: number;
  population_uncovered: number;
  baseline_covered_pct: number;
  weighted_mean_time_min: number;
  weighted_median_time_min: number;
  weighted_p90_time_min: number;
  newly_covered_population: number;
  wow_headline: string;
  cdf: { minutes: number; pct: number }[];
  histogram: { bucket: string; population: number; pct: number }[];
  optimization_curve: { k: number; coverage_pct: number; newly_covered_population: number }[];
}
export interface Cell { lat: number; lon: number; travel_time_min: number; population: number; ward: string; reachable: boolean }
export interface Site {
  rank: number; lat: number; lon: number; ward: string; marginal_population_gain: number;
  coverage_pct_after: number; beneficiary_wards: string[];
}
export interface CapabilityRow {
  emergency: Emergency; label: string; why: string; capable_hospitals: number; covered_pct: number; core_covered_pct: number;
  people_beyond: number; by_evidence_pct: Record<Evidence, number>; gap_vs_general_pp: number;
}
export interface CapabilityCoverage {
  hospitals_in_network: number; note: string; emergencies: CapabilityRow[];
  excluded_facilities: { id: string; name: string; class: string }[];
}
export interface CapabilityHospital {
  id: string; name: string; lat: number; lon: number; facility_class: string; capable: boolean; missing: string[];
  capabilities: Record<string, Evidence>; treats: Record<Emergency, boolean>; reasons: string[]; verified: boolean; notice: string | null;
}
export interface CapabilityCheck {
  label: string; verdict: string; extra_minutes: number | null; missing_at_nearest: string[];
  nearest_any: { name: string; minutes: number; facility_class: string; verified: boolean; notice: string | null } | null;
  nearest_capable: { name: string; minutes: number; facility_class: string; verified: boolean; notice: string | null } | null;
  alternatives: { id: string; name: string; lat: number; lon: number; minutes: number }[];
}
export interface HospitalPin { id: string; name: string; lat: number; lon: number }
export interface CoverageCells { cells: Cell[]; hospitals: HospitalPin[]; placed_stations: Site[] }
export interface Ward {
  ward_id: string; ward: string; unassigned?: boolean; total_population: number; covered_population: number;
  uncovered_population: number; coverage_pct: number; avg_response_min: number; p90_response_min: number; lat: number; lon: number;
}
export interface HospitalRow {
  id: string; name: string; lat: number; lon: number; catchment_population: number; within_target_population: number;
  median_access_min: number; p90_access_min: number; wards_served: number; emergency_department: string | null;
  beds?: number | null; trauma_level?: string | null; people_per_bed?: number | null;
}
export interface EquityBlock {
  wards_considered: number; worst_ward: string; worst_ward_coverage_pct: number; p10_ward_coverage_pct: number;
  median_ward_coverage_pct: number; wards_below_80_pct: number; people_in_wards_below_80_pct: number;
}
export interface Optimize {
  newly_covered_population: number; coverage_pct_before: number; coverage_pct_after: number;
  mean_time_before_min: number; mean_time_after_min: number; p90_time_before_min: number; p90_time_after_min: number;
  strategy_note: string; sites: Site[];
  top_improved_wards: { ward: string; coverage_before_pct: number; coverage_after_pct: number; gain_pp: number; time_saved_min: number }[];
  optimality: null | {
    method: string; objective: string; swaps_applied: number; greedy_newly_covered_population: number;
    refined_newly_covered_population: number; improvement_over_greedy_pct: number; certified_fraction_of_optimum: number;
    candidates_considered: number;
  };
  equity: { before: EquityBlock; after: EquityBlock };
}
export interface Benchmark {
  astar_median_speedup: number; astar_mean_nodes: number; dijkstra_mean_nodes: number; validation_mismatches: number;
  num_queries: number; graph_nodes: number; graph_edges: number; dijkstra_median_ms: number; astar_median_ms: number;
  checks: { name: string; passed: boolean }[]; speedup_distribution: Record<string, number>; stale?: boolean;
}
export interface RouteResult {
  travel_time_min: number; distance_m: number; nearest_hospital_name: string | null; source_type: string;
  nodes_expanded: number; runtime_ms: number; path_coords: [number, number][]; ward: string; baseline_time_min?: number;
}

const cache = new Map<string, Promise<unknown>>();

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      message = body.error?.message ?? body.detail?.[0]?.msg ?? body.detail ?? message;
    } catch { /* keep status text */ }
    throw new Error(String(message));
  }
  return res.json() as Promise<T>;
}

/** GET with a per-URL promise cache so switching controls back and forth is instant. */
export function get<T>(path: string, params?: Record<string, string | number>): Promise<T> {
  const url = params ? `${path}?${new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]))}` : path;
  if (!cache.has(url)) {
    const p = request<T>(url).catch((e) => { cache.delete(url); throw e; });
    cache.set(url, p);
  }
  return cache.get(url) as Promise<T>;
}

export const post = <T,>(path: string, body: unknown): Promise<T> =>
  request<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export interface Async<T> { data: T | null; error: string | null; loading: boolean }

/** Count of requests in flight, so the shell can show one clear "updating" signal for every page. */
let inFlight = 0;
const busyListeners = new Set<() => void>();
const bump = (d: number) => { inFlight = Math.max(0, inFlight + d); busyListeners.forEach((l) => l()); };
export function useBusy(): boolean {
  return useSyncExternalStore(
    (l) => { busyListeners.add(l); return () => { busyListeners.delete(l); }; },
    () => inFlight > 0,
  );
}

/** Keeps the previous result on screen while the next one loads, so layouts never collapse. */
export function useAsync<T>(load: () => Promise<T>, deps: unknown[], refreshKey = 0): Async<T> {
  const [state, setState] = useState<Async<T>>({ data: null, error: null, loading: true });
  const loadRef = useRef(load);
  loadRef.current = load;
  useEffect(() => {
    let live = true;
    let counted = true;
    const done = () => { if (counted) { counted = false; bump(-1); } };
    bump(1);
    setState((s) => ({ ...s, loading: true, error: null }));
    loadRef.current()
      .then((data) => { done(); if (live) setState({ data, error: null, loading: false }); })
      .catch((e: Error) => { done(); if (live) setState((s) => ({ ...s, error: e.message, loading: false })); });
    return () => { live = false; done(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, refreshKey]);
  return state;
}

export const qs = (q: Query) => ({
  threshold_min: q.threshold_min, k: q.k, mode: q.mode, scenario: q.scenario, candidate_strategy: q.candidate_strategy, busy_pct: q.busy_pct,
});
export function clearCache(): void { cache.clear(); }
