import { get, post, qs, useAsync, type CoverageCells, type Optimize, type Overview, type Query, type Ward } from "./api";
import { useControls } from "./controls";

const key = (q: Query) => JSON.stringify(q);

export function useOverview() {
  const { q, refresh } = useControls();
  return useAsync(() => get<Overview>("/api/v1/overview", qs(q)), [key(q)], refresh);
}
export function useCells(kOverride?: number) {
  const { q: base, refresh } = useControls();
  const q = kOverride === undefined ? base : { ...base, k: kOverride };
  return useAsync(() => get<CoverageCells>("/api/v1/coverage/cells", qs(q)), [key(q)], refresh);
}
export function useWards() {
  const { q, refresh } = useControls();
  return useAsync(() => get<{ wards: Ward[] }>("/api/v1/wards", qs(q)).then((r) => r.wards.filter((w) => !w.unassigned && w.total_population >= 1000)), [key(q)], refresh);
}

export function useOptimize() {
  const { q, refresh } = useControls();
  const body = { threshold_min: q.threshold_min, k: q.k, candidate_strategy: q.candidate_strategy, scenario: q.scenario };
  return useAsync(() => post<Optimize>("/api/v1/optimize", body), [JSON.stringify(body)], refresh);
}
