import { Printer } from "@phosphor-icons/react";
import { Skeleton, ErrorNote } from "../components/ui";
import { useControls } from "../lib/controls";
import { int, lakh } from "../lib/format";
import { useOptimize, useOverview, useWards } from "../lib/hooks";
import { PageHead } from "./common";

const Row = ({ k, v }: { k: string; v: string }) => (
  <div className="flex items-baseline justify-between gap-4 border-b border-black/10 py-2 text-sm"><span className="text-black/60">{k}</span><span className="num font-medium">{v}</span></div>
);

/** One printable page: browser Print > Save as PDF gives a case-study-ready summary. */
export function Report() {
  const { q, meta } = useControls();
  const ov = useOverview();
  const opt = useOptimize();
  const wards = useWards();
  const o = ov.data, p = opt.data, w = wards.data;
  const scen = `${q.scenario.replace("_", " ")} (x${meta.traffic_scenarios[q.scenario]}${q.scenario === "measured" ? ", calibrated from observed trips" : ", assumed"})`;
  return (
    <>
      <div className="no-print"><PageHead title="Report" lede="A one-page summary of the current view. Print it or save it as a PDF.">
        <button onClick={() => window.print()} className="press inline-flex items-center gap-2 rounded-full bg-ink px-5 py-2.5 text-sm font-medium text-white hover:bg-accent"><Printer size={16} weight="bold" /> Print or save as PDF</button>
      </PageHead></div>
      {(ov.error || opt.error) && <ErrorNote message={(ov.error ?? opt.error)!} />}
      <article className="report-sheet rounded-[1.75rem] bg-white p-8 text-[#151312] shadow-[0_30px_60px_-30px_rgba(0,0,0,0.5)] md:p-10">
        <p className="text-xs font-medium uppercase tracking-[0.18em] text-accent">GoldenHour AI &middot; {meta.city}</p>
        <h2 className="mt-1 text-3xl font-medium tracking-tight">Emergency coverage summary</h2>
        <p className="mt-1 text-sm text-black/60">{q.target_min}-minute target, {q.delay_min} min dispatch delay ({q.threshold_min} min of travel), {scen}, {q.mode === "ambulance_reach" ? "ambulance reach" : "hospital access"}, {q.k} new stations.</p>
        {!o ? <Skeleton className="mt-6 h-40" /> : (
          <div className="mt-6 grid gap-x-10 gap-y-1 md:grid-cols-2">
            <div>
              <Row k="People inside the window" v={`${o.population_covered_pct.toFixed(1)}% (${lakh(o.population_covered)} lakh)`} />
              <Row k="Without new stations" v={`${o.baseline_covered_pct.toFixed(1)}%`} />
              {o.availability && o.availability.busy_pct > 0 && <Row k={`Expected, ${o.availability.busy_pct}% of bases busy`} v={`${o.availability.expected_covered_pct.toFixed(1)}% (today ${o.availability.baseline_expected_covered_pct.toFixed(1)}%)`} />}
              <Row k={`Core area (within ${o.core.radius_km.toFixed(0)} km)`} v={`${o.core.baseline_covered_pct.toFixed(1)}% to ${o.core.covered_pct.toFixed(1)}%`} />
              <Row k="People beyond the target" v={`${lakh(o.population_uncovered)} lakh`} />
            </div>
            <div>
              <Row k="Mean travel time" v={`${o.weighted_mean_time_min.toFixed(1)} min`} />
              <Row k="Median / p90" v={`${o.weighted_median_time_min.toFixed(1)} / ${o.weighted_p90_time_min.toFixed(1)} min`} />
              <Row k="People represented" v={int(o.population_total)} />
            </div>
          </div>
        )}
        {p && p.sites.length > 0 && (
          <>
            <h3 className="mt-8 text-lg font-medium">Recommended stations</h3>
            <table className="num mt-2 w-full text-sm"><thead><tr className="border-b border-black/20 text-left text-[11px] uppercase tracking-wider text-black/50"><th className="py-1.5">#</th><th>Ward</th><th className="text-right">New people</th><th className="text-right">Coverage after</th></tr></thead>
              <tbody>{p.sites.map((s) => <tr key={s.rank} className="border-b border-black/10"><td className="py-1.5">{s.rank}</td><td className="font-sans">{s.ward}</td><td className="text-right">{int(s.marginal_population_gain)}</td><td className="text-right">{s.coverage_pct_after.toFixed(2)}%</td></tr>)}</tbody></table>
            {p.optimality && <p className="mt-3 text-sm text-black/70">Plan quality: at least <b className="num">{(p.optimality.certified_fraction_of_optimum * 100).toFixed(0)}%</b> of the best possible coverage over {p.optimality.candidates_considered} candidate sites ({p.optimality.method}).</p>}
            <p className="mt-1 text-sm text-black/70">Fairness: wards below 80% coverage go from <b className="num">{p.equity.before.wards_below_80_pct}</b> to <b className="num">{p.equity.after.wards_below_80_pct}</b>; people in them from <span className="num">{int(p.equity.before.people_in_wards_below_80_pct)}</span> to <span className="num">{int(p.equity.after.people_in_wards_below_80_pct)}</span>.</p>
          </>
        )}
        {w && (
          <>
            <h3 className="mt-8 text-lg font-medium">Ten wards with the most people beyond the target</h3>
            <table className="num mt-2 w-full text-sm"><thead><tr className="border-b border-black/20 text-left text-[11px] uppercase tracking-wider text-black/50"><th className="py-1.5">Ward</th><th className="text-right">People</th><th className="text-right">Coverage</th><th className="text-right">Beyond target</th></tr></thead>
              <tbody>{[...w].sort((a, b) => b.uncovered_population - a.uncovered_population).slice(0, 10).map((r) => <tr key={r.ward_id} className="border-b border-black/10"><td className="py-1.5 font-sans">{r.ward}</td><td className="text-right">{int(r.total_population)}</td><td className="text-right">{r.coverage_pct.toFixed(0)}%</td><td className="text-right">{int(r.uncovered_population)}</td></tr>)}</tbody></table>
          </>
        )}
        <h3 className="mt-8 text-lg font-medium">Read these numbers with care</h3>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-black/70">
          <li>{q.scenario === "measured" ? "Times are road-network estimates scaled by a multiplier calibrated from observed trips; they are not measured response times." : "Times are road-network estimates under an assumed congestion multiplier, not measured response times."}</li>
          <li>Population is a modelled 2020 estimate (WorldPop, 100 m). Wards and hospitals come from community-edited OpenStreetMap.</li>
          <li>The study-area edge is under-covered because hospitals just outside it are not modelled; sites there mean &quot;needs attention&quot;, not exact locations.</li>
          <li>Dispatch delay and the share of time bases are busy are single numbers you set; live traffic, crew rosters and hospital occupancy are not modelled.</li>
        </ul>
        <p className="mt-6 text-xs text-black/40">Generated {new Date().toLocaleDateString("en-IN", { dateStyle: "long" })}. Road data &copy; OpenStreetMap contributors; population WorldPop (CC BY 4.0).</p>
      </article>
    </>
  );
}
