import { motion } from "framer-motion";
import { useState } from "react";
import { Scales, SealCheck } from "@phosphor-icons/react";
import { CoverageMap } from "../components/CoverageMap";
import { CountUp, Delta, Empty, ErrorNote, Skeleton, Spot, spring } from "../components/ui";
import { clearCache } from "../lib/api";
import { useControls } from "../lib/controls";
import { int } from "../lib/format";
import { useCells, useOptimize } from "../lib/hooks";
import { Segmented } from "../components/ui";
import { Controls, PageHead } from "./common";

const Stat = ({ label, children }: { label: string; children: React.ReactNode }) => (
  <div><p className="text-[11px] uppercase tracking-[0.14em] text-white/45">{label}</p><div className="mt-1 text-2xl font-medium">{children}</div></div>
);

export function Siting() {
  const { q, meta, focus, bump } = useControls();
  const opt = useOptimize();
  const cells = useCells();
  const baseCells = useCells(0);
  const [view, setView] = useState<"plan" | "compare">("plan");
  const [hi, setHi] = useState<number | null>(null);
  const o = opt.data;
  const op = o?.optimality;
  return (
    <>
      <PageHead title="Station siting" lede={o?.strategy_note ?? "Where new ambulance stations bring the most people inside the target."}>
        <Segmented tone="light" size="sm" value={view} onChange={setView} options={[{ value: "plan", label: "Plan" }, { value: "compare", label: "Before / after", title: "Two synchronised maps" }]} />
        <Controls />
      </PageHead>
      {opt.error && <div className="mb-3"><ErrorNote message={opt.error} onRetry={() => { clearCache(); bump(); }} /></div>}
      {q.k === 0 && <div className="panel-dark mb-4 rounded-[1.75rem]"><Empty title="No stations selected" hint="Use the + button above to add stations and see where they should go." /></div>}
      <div className="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
        {view === "plan" ? (
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={spring} className="relative isolate h-[420px] overflow-hidden rounded-[1.75rem] bg-[#d7d6d4] lg:h-auto lg:min-h-[640px]">
            <CoverageMap className="size-full" cells={cells.data?.cells ?? []} hospitals={cells.data?.hospitals ?? []} sites={o?.sites ?? []} threshold={q.threshold_min}
              center={meta.center} focus={focus} highlightSite={hi} />
          </motion.div>
        ) : (
          <div className="grid gap-3 lg:min-h-[640px] lg:grid-rows-2">
            {([["Before: today's network", baseCells.data, []], [`After: +${q.k} stations`, cells.data, o?.sites ?? []]] as const).map(([label, data, sites]) => (
              <div key={label} className="relative isolate h-[300px] overflow-hidden rounded-[1.75rem] bg-[#d7d6d4] lg:h-auto">
                <CoverageMap className="size-full" syncGroup="compare" cells={data?.cells ?? []} hospitals={data?.hospitals ?? []} sites={[...sites]} threshold={q.threshold_min} center={meta.center} focus={null} />
                <span className="glass pointer-events-none absolute left-3 top-3 z-[500] rounded-full px-3 py-1 text-xs font-medium">{label}</span>
              </div>
            ))}
          </div>
        )}
        <div className="flex flex-col gap-4">
          <Spot className="panel-dark rounded-[1.75rem] p-6">
            {o ? (
              <div className="grid grid-cols-2 gap-x-6 gap-y-5">
                <Stat label="People newly covered"><CountUp value={o.newly_covered_population / 1e5} decimals={2} /> <span className="text-sm text-white/50">lakh</span></Stat>
                <Stat label="Coverage"><CountUp value={o.coverage_pct_after} decimals={1} suffix="%" /> <Delta value={o.coverage_pct_after - o.coverage_pct_before} /></Stat>
                <Stat label="Mean travel"><CountUp value={o.mean_time_after_min} decimals={1} /> <span className="text-sm text-white/50">min, was {o.mean_time_before_min.toFixed(1)}</span></Stat>
                <Stat label="Slowest 10%"><CountUp value={o.p90_time_after_min} decimals={1} /> <span className="text-sm text-white/50">min, was {o.p90_time_before_min.toFixed(1)}</span></Stat>
              </div>
            ) : <div className="grid grid-cols-2 gap-4"><Skeleton className="h-14" /><Skeleton className="h-14" /><Skeleton className="h-14" /><Skeleton className="h-14" /></div>}
          </Spot>

          <Spot className="panel-dark rounded-[1.75rem] p-6">
            <h2 className="text-lg font-medium tracking-tight">Recommended sites</h2>
            {o && o.sites.length === 0 && <Empty title="Nothing to place" hint="Everyone is already inside the target, or no candidate site helps." />}
            <ul className="mt-3 divide-y divide-white/[0.07]">
              {o?.sites.map((s) => (
                <motion.li key={s.rank} layout initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ ...spring, delay: s.rank * 0.05 }}
                  onMouseEnter={() => setHi(s.rank)} onMouseLeave={() => setHi(null)}
                  className="group flex items-center gap-3 rounded-xl px-1 py-3 transition-colors duration-300 hover:bg-white/[0.06]">
                  <span className="num grid size-8 shrink-0 place-items-center rounded-full bg-accent text-sm font-medium text-white transition-transform duration-300 group-hover:scale-110">{s.rank}</span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{s.ward}</p>
                    <p className="truncate text-xs text-white/50">Also helps {s.beneficiary_wards.slice(1, 3).join(", ") || "nearby wards"}</p>
                  </div>
                  <div className="text-right"><p className="num text-sm">+{int(s.marginal_population_gain)}</p><p className="num text-xs text-white/50">to {s.coverage_pct_after.toFixed(1)}%</p></div>
                </motion.li>
              ))}
            </ul>
          </Spot>

          {op && (
            <Spot className="panel-dark rounded-[1.75rem] p-6">
              <div className="flex items-center gap-2"><SealCheck size={20} weight="fill" className="text-ok" /><h2 className="text-lg font-medium tracking-tight">How good is this plan?</h2></div>
              <div className="mt-3 flex items-end gap-3">
                <CountUp value={op.certified_fraction_of_optimum * 100} decimals={0} suffix="%" className="text-4xl font-medium" />
                <p className="pb-1 text-xs text-white/55">proven minimum share of the best possible coverage over {op.candidates_considered} candidate sites</p>
              </div>
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10"><motion.div className="h-full rounded-full bg-gradient-to-r from-accent-deep to-accent" initial={{ width: 0 }} animate={{ width: `${op.certified_fraction_of_optimum * 100}%` }} transition={spring} /></div>
              <p className="mt-3 text-xs leading-relaxed text-white/55">
                {op.method}. Greedy alone: <span className="num text-white/80">{int(op.greedy_newly_covered_population)}</span> new people; after {op.swaps_applied} swap{op.swaps_applied === 1 ? "" : "s"}: <span className="num text-white/80">{int(op.refined_newly_covered_population)}</span> ({op.improvement_over_greedy_pct >= 0 ? "+" : ""}{op.improvement_over_greedy_pct.toFixed(2)}%). The bound is a worst case; the true optimum may be closer.
              </p>
            </Spot>
          )}

          {o && (
            <Spot className="panel-dark rounded-[1.75rem] p-6">
              <div className="flex items-center gap-2"><Scales size={20} className="text-rose" /><h2 className="text-lg font-medium tracking-tight">Fairness across wards</h2></div>
              <table className="mt-3 w-full text-sm">
                <thead><tr className="text-left text-[10px] uppercase tracking-[0.14em] text-white/45"><th className="pb-2 font-medium">Measure</th><th className="pb-2 text-right font-medium">Today</th><th className="pb-2 text-right font-medium">With stations</th></tr></thead>
                <tbody className="divide-y divide-white/[0.07]">
                  {([
                    ["Wards below 80%", (e: typeof o.equity.before) => int(e.wards_below_80_pct)],
                    ["People in those wards", (e: typeof o.equity.before) => int(e.people_in_wards_below_80_pct)],
                    ["10th-percentile ward", (e: typeof o.equity.before) => `${e.p10_ward_coverage_pct.toFixed(1)}%`],
                  ] as const).map(([label, f]) => (
                    <tr key={label} className="transition-colors hover:bg-white/[0.04]"><td className="py-2.5 text-white/80">{label}</td><td className="num py-2.5 text-right text-white/60">{f(o.equity.before)}</td><td className="num py-2.5 text-right">{f(o.equity.after)}</td></tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-2 text-xs text-white/50">{o.equity.before.wards_considered} wards of 5,000+ people. Pick the Equity objective to favour poorly covered wards.</p>
            </Spot>
          )}
        </div>
      </div>
    </>
  );
}
