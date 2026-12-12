import { motion } from "framer-motion";
import { CheckCircle, XCircle, Path } from "@phosphor-icons/react";
import { useState } from "react";
import { CoverageMap } from "../components/CoverageMap";
import { CountUp, Empty, ErrorNote, Segmented, Skeleton, Spot, spring } from "../components/ui";
import { get, post, useAsync, type Benchmark, type RouteResult } from "../lib/api";
import { useControls } from "../lib/controls";
import { int } from "../lib/format";
import { useCells } from "../lib/hooks";
import { PageHead } from "./common";

const K = ({ label, children, sub }: { label: string; children: React.ReactNode; sub?: string }) => (
  <div><p className="text-[11px] uppercase tracking-[0.14em] text-white/45">{label}</p><div className="mt-1 text-3xl font-medium">{children}</div>{sub && <p className="mt-0.5 text-xs text-white/50">{sub}</p>}</div>
);

export function Algorithms() {
  const { q, meta, refresh } = useControls();
  const bench = useAsync(() => get<Benchmark>("/api/v1/benchmarks/latest"), [], refresh);
  const cells = useCells();
  const [pt, setPt] = useState({ lat: 12.97, lon: 77.75 });
  const [algo, setAlgo] = useState<"astar" | "dijkstra">("astar");
  const route = useAsync(
    () => post<RouteResult>("/api/v1/route", { ...pt, algorithm: algo, k: q.k, threshold_min: q.threshold_min, mode: q.mode, scenario: q.scenario, compare: false }),
    [pt.lat, pt.lon, algo, q.k, q.threshold_min, q.mode, q.scenario], refresh);
  const b = bench.data;
  const r = route.data;
  return (
    <>
      <PageHead title="Algorithms" lede="Binary heap, Dijkstra, A* with landmark bounds, multi-source Dijkstra and lazy-greedy siting are written from scratch. NetworkX only checks the answers." />
      <div className="grid gap-4 lg:grid-cols-[1fr_1.15fr]">
        <div className="flex flex-col gap-4">
          <Spot className="panel-dark rounded-[1.75rem] p-6">
            {b ? (
              <div className="grid grid-cols-2 gap-x-6 gap-y-6">
                <K label="A* speedup" sub="median, vs Dijkstra"><CountUp value={b.astar_median_speedup} decimals={1} suffix="x" /></K>
                <K label="Cost mismatches" sub={`${b.num_queries} random queries`}><CountUp value={b.validation_mismatches} /></K>
                <K label="Nodes expanded" sub={`Dijkstra ${(b.dijkstra_mean_nodes / 1e3).toFixed(0)}k`}><CountUp value={b.astar_mean_nodes / 1e3} decimals={1} suffix="k" /></K>
                <K label="Road graph" sub={`${(b.graph_edges / 1e3).toFixed(0)}k directed edges`}><CountUp value={b.graph_nodes / 1e3} decimals={0} suffix="k" /></K>
              </div>
            ) : bench.error ? <ErrorNote message={bench.error} /> : <Skeleton className="h-32" />}
            {b?.stale && <p className="mt-3 text-xs text-accent">This benchmark was recorded on a different graph. Re-run scripts.benchmark_algorithms.</p>}
          </Spot>
          {b && (
            <Spot className="panel-dark rounded-[1.75rem] p-6">
              <h2 className="text-lg font-medium tracking-tight">Query time</h2>
              {([["Dijkstra", b.dijkstra_median_ms, "bg-white/35"], ["A* with landmarks", b.astar_median_ms, "bg-accent"]] as const).map(([name, ms, tone], i) => (
                <div key={name} className="mt-3">
                  <div className="mb-1 flex justify-between text-xs"><span className="text-white/70">{name}</span><span className="num">{ms.toFixed(0)} ms</span></div>
                  <div className="h-2 overflow-hidden rounded-full bg-white/10"><motion.div className={`h-full rounded-full ${tone}`} initial={{ width: 0 }} animate={{ width: `${(ms / b.dijkstra_median_ms) * 100}%` }} transition={{ ...spring, delay: i * 0.12 }} /></div>
                </div>
              ))}
              <h2 className="mt-6 text-lg font-medium tracking-tight">Correctness checks</h2>
              <ul className="mt-2 divide-y divide-white/[0.07]">
                {b.checks.map((c) => (
                  <li key={c.name} className="flex items-center gap-2.5 py-2 text-sm transition-colors hover:text-white">
                    {c.passed ? <CheckCircle size={18} weight="fill" className="shrink-0 text-ok" /> : <XCircle size={18} weight="fill" className="shrink-0 text-accent" />}
                    <span className="text-white/80">{c.name}</span>
                  </li>
                ))}
              </ul>
            </Spot>
          )}
          {bench.error && !b && <div className="panel-dark rounded-[1.75rem]"><Empty title="No stored benchmark" hint="Run python -m scripts.benchmark_algorithms, then refresh." /></div>}
        </div>

        <Spot className="panel-dark flex flex-col rounded-[1.75rem] p-4 md:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 px-1">
            <h2 className="flex items-center gap-2 text-lg font-medium tracking-tight"><Path size={20} className="text-accent" /> Try a route</h2>
            <Segmented size="sm" value={algo} onChange={setAlgo} options={[{ value: "astar", label: "A*" }, { value: "dijkstra", label: "Dijkstra" }]} />
          </div>
          <p className="mt-1 px-1 text-xs text-white/50">Click anywhere on the map. The route runs live from the nearest ambulance base to that point.</p>
          <div className="isolate relative mt-3 h-[360px] overflow-hidden rounded-2xl lg:h-auto lg:min-h-[420px] lg:flex-1">
            <CoverageMap className="size-full" cells={[]} hospitals={cells.data?.hospitals ?? []} sites={q.k ? cells.data?.placed_stations ?? [] : []} threshold={q.threshold_min}
              center={meta.center} focus={null} route={r?.path_coords ?? null} onPick={(lat, lon) => setPt({ lat, lon })} />
            {route.loading && <div className="skel pointer-events-none absolute inset-x-0 top-0 h-1" />}
          </div>
          {route.error && <div className="mt-3"><ErrorNote message={route.error} /></div>}
          {r && (
            <div className="mt-4 grid grid-cols-3 gap-4 px-1">
              <K label="Travel time"><CountUp value={r.travel_time_min} decimals={1} /><span className="text-sm text-white/50"> min</span></K>
              <K label="Distance"><CountUp value={r.distance_m / 1000} decimals={1} /><span className="text-sm text-white/50"> km</span></K>
              <K label="Search"><span className="num">{int(r.nodes_expanded)}</span><span className="text-sm text-white/50"> nodes, {r.runtime_ms.toFixed(1)} ms</span></K>
              <p className="col-span-3 truncate text-xs text-white/55">From {r.nearest_hospital_name ?? r.source_type} to {r.ward}</p>
            </div>
          )}
        </Spot>
      </div>
    </>
  );
}
