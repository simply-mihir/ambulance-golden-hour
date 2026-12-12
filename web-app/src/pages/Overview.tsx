import { motion } from "framer-motion";
import { ArrowUpRight, CaretDown, DotsThree, MapPin } from "@phosphor-icons/react";
import { useMemo, useState } from "react";
import { CoverageMap } from "../components/CoverageMap";
import { Sparkline, TravelChart } from "../components/Charts";
import { CountUp, Delta, Empty, ErrorNote, MagneticButton, Segmented, Skeleton, Spot, spring } from "../components/ui";
import { clearCache, type Ward } from "../lib/api";
import { useControls } from "../lib/controls";
import { int, lakh } from "../lib/format";
import { useCells, useOverview, useWards } from "../lib/hooks";
import { Controls, PageHead, exportWards } from "./common";

const reveal = (i: number) => ({ initial: { opacity: 0, y: 18 }, animate: { opacity: 1, y: 0 }, transition: { ...spring, delay: 0.08 * i } });

function OverviewCard() {
  const ov = useOverview();
  const { q } = useControls();
  const o = ov.data;
  return (
    <Spot className="glass rounded-3xl p-5">
      <p className="text-sm text-white/80">Overview</p>
      {o ? (
        <div className="mt-3 grid grid-cols-3 gap-3">
          <div>
            <div className="flex items-baseline gap-1"><CountUp value={o.population_covered_pct} decimals={1} suffix="%" className="text-[1.7rem] font-medium leading-none" /></div>
            <p className="mt-1.5 text-[11px] leading-tight text-white/65">Inside {q.threshold_min} min</p>
            {q.k > 0 && <Delta value={o.population_covered_pct - o.baseline_covered_pct} />}
          </div>
          <div>
            <CountUp value={o.population_covered / 1e5} decimals={1} className="text-[1.7rem] font-medium leading-none" />
            <p className="mt-1.5 text-[11px] leading-tight text-white/65">Lakh people reached</p>
          </div>
          <div>
            <CountUp value={o.weighted_mean_time_min} decimals={1} className="text-[1.7rem] font-medium leading-none" />
            <p className="mt-1.5 text-[11px] leading-tight text-white/65">Mean minutes</p>
          </div>
        </div>
      ) : (
        <div className="mt-3 grid grid-cols-3 gap-3"><Skeleton className="h-14" /><Skeleton className="h-14" /><Skeleton className="h-14" /></div>
      )}
    </Spot>
  );
}

function StationsCard() {
  const ov = useOverview();
  const { q, set, setPage } = useControls();
  const o = ov.data;
  const cur = o?.optimization_curve.find((p) => p.k === q.k);
  return (
    <Spot className="glass flex flex-col rounded-3xl p-4">
      <div className="flex items-start justify-between">
        <p className="text-sm text-white/80">Stations</p>
        <button aria-label="Open station siting" onClick={() => setPage("siting")} className="press grid size-7 place-items-center rounded-full bg-black/55 text-white hover:bg-accent"><ArrowUpRight size={13} weight="bold" /></button>
      </div>
      <div className="mt-1 flex items-baseline gap-2">
        <span className="num text-2xl font-medium">+{q.k}</span>
        {cur && <span className="num text-xs text-white/60">{cur.coverage_pct.toFixed(1)}%</span>}
      </div>
      <div className="mt-2">
        {o ? <Sparkline points={o.optimization_curve.map((p) => ({ x: p.k, y: p.coverage_pct }))} activeX={q.k} onPick={(k) => set({ k })} format={(p) => `${p.x} stations: ${p.y.toFixed(1)}%`} /> : <Skeleton className="h-16" />}
      </div>
    </Spot>
  );
}

function ReachCard() {
  const ov = useOverview();
  const { q, setPage } = useControls();
  const o = ov.data;
  const nearest = o?.cdf.reduce((a, b) => (Math.abs(b.minutes - q.threshold_min) < Math.abs(a.minutes - q.threshold_min) ? b : a));
  return (
    <Spot className="glass flex flex-col rounded-3xl p-4">
      <div className="flex items-start justify-between">
        <p className="text-sm text-white/80">Reach</p>
        <button aria-label="Open algorithms" onClick={() => setPage("algorithms")} className="press grid size-7 place-items-center rounded-full bg-black/55 text-white hover:bg-accent"><ArrowUpRight size={13} weight="bold" /></button>
      </div>
      <div className="mt-1 flex items-baseline gap-2">
        <span className="num text-2xl font-medium">{o?.weighted_p90_time_min.toFixed(1) ?? "--"}</span>
        <span className="num text-xs text-white/60">p90 min</span>
      </div>
      {o && <p className="mt-1 text-[11px] leading-tight text-white/55" title="The study-area edge is under-covered because hospitals just outside it are not modelled.">Within {o.core.radius_km.toFixed(0)} km of centre: <span className="num text-white/80">{o.core.covered_pct.toFixed(1)}%</span></p>}
      {o?.availability && o.availability.busy_pct > 0 && <p className="mt-0.5 text-[11px] leading-tight text-white/55" title={o.availability.note}>If {o.availability.busy_pct}% busy: <span className="num text-white/80">{o.availability.expected_covered_pct.toFixed(1)}%</span> covered</p>}
      <div className="mt-2">
        {o && nearest ? <Sparkline points={o.cdf.map((p) => ({ x: p.minutes, y: p.pct }))} yDomain={[0, 100]} activeX={nearest.minutes} format={(p) => `${p.x} min: ${p.y.toFixed(1)}% reached`} /> : <Skeleton className="h-16" />}
      </div>
    </Spot>
  );
}

function KeyWards({ wards }: { wards: Ward[] | null }) {
  const { setFocus } = useControls();
  const [hover, setHover] = useState<number | null>(null);
  const bars = useMemo(() => {
    if (!wards) return [];
    const total = wards.reduce((s, w) => s + w.uncovered_population, 0) || 1;
    return [...wards].sort((a, b) => b.uncovered_population - a.uncovered_population).slice(0, 4)
      .map((w) => ({ name: w.ward, share: (100 * w.uncovered_population) / total, people: w.uncovered_population, ward: w }));
  }, [wards]);
  const max = Math.max(1, ...bars.map((b) => b.share));
  return (
    <Spot className="glass w-full rounded-3xl p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm text-white/80">Biggest gaps, share of all unreached</p>
          <p className="mt-0.5 text-xs text-white/60"><span className="num text-white">{wards ? int(wards.length) : "--"}</span> wards ranked</p>
        </div>
        <span className="grid size-8 place-items-center rounded-full bg-black/55"><MapPin size={14} weight="bold" /></span>
      </div>
      <div className="mt-4 grid h-36 grid-cols-4 items-end gap-2">
        {wards ? bars.map((b, i) => (
          <button key={b.name} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}
            onClick={() => b.ward && setFocus({ lat: b.ward.lat, lon: b.ward.lon, label: b.ward.ward })}
            className="group flex h-full flex-col justify-end text-left" aria-label={`${b.name}: ${b.share.toFixed(0)}% of people beyond target`}>
            <span className="num mb-1 text-sm font-medium">{b.share.toFixed(0)}%</span>
            <motion.span className="relative block overflow-hidden rounded-md bg-white/18 ring-1 ring-white/15" initial={{ height: 0 }} animate={{ height: `${Math.max(12, (b.share / max) * 78)}%` }} transition={{ ...spring, delay: i * 0.07 }}
              style={{ filter: hover === i ? "brightness(1.25)" : undefined }}>
              <span className="absolute inset-x-0 bottom-0 h-3/5 bg-gradient-to-t from-accent to-transparent opacity-90 transition-transform duration-500 group-hover:scale-y-110" />
            </motion.span>
            <span className="mt-1.5 line-clamp-1 text-[10px] text-white/70">{b.name}</span>
          </button>
        )) : Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-full" />)}
      </div>
      <p className="num mt-3 h-4 text-[11px] text-white/70">{hover !== null ? `${int(bars[hover].people)} people beyond target` : `${bars.reduce((s, b) => s + b.share, 0).toFixed(0)}% of everyone beyond target`}</p>
    </Spot>
  );
}

function PeakDot({ value, target }: { value: number; target: number }) {
  const left = Math.min(100, (value / (target * 2)) * 100);
  return (
    <span className="relative block h-1 w-14 rounded-full bg-white/15" aria-hidden>
      <span className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-white/20 to-white/50" style={{ width: `${left}%` }} />
      <span className={`absolute top-1/2 size-2.5 -translate-y-1/2 rounded-full ring-2 ring-panel ${value > target ? "bg-accent" : "bg-ok"}`} style={{ left: `calc(${left}% - 5px)` }} />
    </span>
  );
}

type Sort = "gap" | "low" | "people";
function WardTable({ wards, loading, error, onRetry }: { wards: Ward[] | null; loading: boolean; error: string | null; onRetry: () => void }) {
  const { q, setFocus, setPage } = useControls();
  const [sort, setSort] = useState<Sort>("gap");
  const [open, setOpen] = useState(false);
  const rows = useMemo(() => {
    if (!wards) return [];
    const by: Record<Sort, (a: Ward, b: Ward) => number> = {
      gap: (a, b) => b.uncovered_population - a.uncovered_population,
      low: (a, b) => a.coverage_pct - b.coverage_pct,
      people: (a, b) => b.total_population - a.total_population,
    };
    return [...wards].sort(by[sort]).slice(0, open ? 12 : 5);
  }, [wards, sort, open]);
  const cols = "grid-cols-[1.5fr_1fr_1.2fr_auto] sm:grid-cols-[1.5fr_1fr_1.3fr_.7fr_.9fr_auto]";
  return (
    <Spot className="panel-dark rounded-[1.75rem] p-5 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-medium tracking-tight">Wards by coverage gap</h2>
        <Segmented size="sm" value={sort} onChange={setSort} options={[{ value: "gap", label: "Largest gap" }, { value: "low", label: "Lowest coverage" }, { value: "people", label: "Most people" }]} />
      </div>
      {error && <div className="mt-4 text-white"><ErrorNote message={error} onRetry={onRetry} /></div>}
      <div className="mt-4 overflow-x-auto">
        <div className={`grid ${cols} gap-x-3 border-b border-white/10 pb-2 text-[10px] font-medium uppercase tracking-[0.14em] text-white/45`}>
          <span>Ward</span><span>People</span><span>Coverage</span><span className="hidden sm:block">Mean</span><span className="hidden sm:block">p90</span><span className="w-6" />
        </div>
        {!wards && loading && Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="my-2 h-9" />)}
        {wards && rows.length === 0 && <Empty title="No wards to show" hint="Lower the population filter or pick a longer travel-time target." />}
        <ul className="divide-y divide-white/[0.06]">
          {rows.map((w, i) => (
            <motion.li key={w.ward_id} layout initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ ...spring, delay: i * 0.03 }}
              className="group">
              <button onClick={() => { setFocus({ lat: w.lat, lon: w.lon, label: w.ward }); document.getElementById("map-hero")?.scrollIntoView({ behavior: "smooth", block: "center" }); }}
                className={`grid ${cols} w-full items-center gap-x-3 rounded-xl px-1 py-2.5 text-left text-sm transition-colors duration-300 hover:bg-white/[0.06]`}>
                <span className="truncate font-medium">{w.ward}</span>
                <span className="num text-white/75">{int(w.total_population)}</span>
                <span className="flex items-center gap-2">
                  <span className="relative h-1.5 w-full max-w-[84px] overflow-hidden rounded-full bg-white/12">
                    <motion.span className={`absolute inset-y-0 left-0 rounded-full ${w.coverage_pct < 50 ? "bg-accent" : w.coverage_pct < 80 ? "bg-rose" : "bg-ok"}`} initial={{ width: 0 }} animate={{ width: `${w.coverage_pct}%` }} transition={spring} />
                  </span>
                  <span className="num text-xs text-white/70">{w.coverage_pct.toFixed(0)}%</span>
                </span>
                <span className="num hidden text-white/75 sm:block">{w.avg_response_min.toFixed(1)}</span>
                <span className="hidden items-center gap-2 sm:flex"><PeakDot value={w.p90_response_min} target={q.threshold_min} /><span className="num text-xs text-white/60">{w.p90_response_min.toFixed(0)}</span></span>
                <span className="grid size-6 place-items-center text-white/40 transition group-hover:text-accent"><DotsThree size={20} weight="bold" /></span>
              </button>
            </motion.li>
          ))}
        </ul>
      </div>
      {wards && wards.length > 5 && (
        <div className="mt-3 flex items-center justify-between">
          <button onClick={() => setOpen((o) => !o)} className="press inline-flex items-center gap-1.5 rounded-full bg-white/8 px-3.5 py-1.5 text-xs font-medium hover:bg-white/15">
            {open ? "Show fewer" : "Show more"} <CaretDown size={12} weight="bold" className={`transition-transform duration-300 ${open ? "rotate-180" : ""}`} />
          </button>
          <button onClick={() => setPage("wards")} className="press text-xs text-white/55 hover:text-accent">All {int(wards.length)} wards</button>
        </div>
      )}
    </Spot>
  );
}

export function Overview() {
  const { q, set, meta, setPage, focus, bump } = useControls();
  const ov = useOverview();
  const cells = useCells();
  const wards = useWards();
  const o = ov.data;
  const buckets = useMemo(() => {
    if (!o) return [];
    let cum = 0;
    return o.histogram.filter((_h, i, arr) => i < 7 || arr.slice(i).some((x) => x.pct > 0)).map((h) => {
      cum += h.pct;
      return { label: h.bucket, pct: h.pct, people: h.population, cumulative: Math.min(100, cum), inside: Number(h.bucket.split("-")[0].replace("+", "")) < q.threshold_min };
    });
  }, [o, q.threshold_min]);
  const retry = () => { clearCache(); bump(); };
  return (
    <>
      <PageHead title="Coverage Dashboard" lede={o?.mode_note ?? "Where an ambulance can reach people inside the golden window."}>
        <Controls onExport={wards.data ? () => exportWards(wards.data!) : undefined} />
      </PageHead>

      {(ov.error || cells.error) && <div className="mb-3"><ErrorNote message={(ov.error ?? cells.error)!} onRetry={retry} /></div>}

      <motion.section id="map-hero" {...reveal(0)} className="relative overflow-hidden rounded-[1.75rem] bg-[#d7d6d4] shadow-[inset_0_0_0_1px_rgba(21,19,18,0.08)]">
        <div className="isolate h-72 md:absolute md:inset-0 md:h-auto">
          <CoverageMap className="size-full" cells={cells.data?.cells ?? []} hospitals={cells.data?.hospitals ?? []} sites={q.k ? cells.data?.placed_stations ?? [] : []}
            threshold={q.threshold_min} center={meta.center} focus={focus} />
        </div>
        <div className="pointer-events-none absolute inset-0 hidden bg-gradient-to-r from-[#d7d6d4]/45 via-transparent to-[#d7d6d4]/30 md:block" />
        <div className="relative grid gap-3 p-3 md:min-h-[560px] md:grid-cols-[21.5rem_1fr_19rem] md:p-5 md:pointer-events-none">
          <div className="flex flex-col gap-3 md:pointer-events-auto">
            <OverviewCard />
            <div className="grid grid-cols-2 gap-3"><StationsCard /><ReachCard /></div>
          </div>
          <div className="hidden md:block" />
          <div className="flex md:items-end md:pointer-events-auto"><KeyWards wards={wards.data} /></div>
        </div>
        {cells.loading && !cells.data && <div className="skel absolute inset-0 hidden md:block" aria-hidden />}
      </motion.section>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1.18fr_1fr]">
        <motion.div {...reveal(1)}><WardTable wards={wards.data} loading={wards.loading} error={wards.error} onRetry={retry} /></motion.div>
        <div className="flex flex-col gap-4">
          <motion.div {...reveal(2)}>
            <Spot className="panel-dark rounded-[1.75rem] p-5 md:p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-medium tracking-tight">People reached, by minute</h2>
                <Segmented size="sm" value={q.target_min} onChange={(v) => set({ target_min: v })} options={meta.thresholds_min.map((t) => ({ value: t, label: `${t}` , title: `${t}-minute target` }))} />
              </div>
              <div className="mt-4">
                {o ? <TravelChart buckets={buckets} targetLabel={`${q.threshold_min} minute target`} /> : <Skeleton className="h-48" />}
              </div>
              <p className="mt-2 text-xs text-white/50">Bars: share of people per band. Line: cumulative share. Red bars miss the {q.threshold_min}-minute target.</p>
            </Spot>
          </motion.div>
          <motion.div {...reveal(3)} className="relative overflow-hidden rounded-[1.75rem] bg-gradient-to-r from-accent-deep via-[#7a2528] to-accent p-4 pl-6 text-white shadow-[0_24px_40px_-24px_rgba(224,71,79,0.7)] md:flex md:items-center md:justify-between md:gap-4">
            <p className="text-sm leading-snug md:max-w-[26rem]">
              {q.mode === "hospital_access" ? "Hospital access ignores new stations, since they are ambulance bases. Switch to Reach to see their effect." : q.k > 0 && o ? <>Adding <b className="num">{q.k}</b> stations brings <b className="num">{lakh(o.newly_covered_population)} lakh</b> more people inside {q.threshold_min} minutes.</> : "Add stations to see who they bring inside the target."}
            </p>
            <MagneticButton onClick={() => setPage("siting")} className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-ink px-5 py-2.5 text-sm font-medium text-white hover:bg-black md:mt-0">
              Plan stations <ArrowUpRight size={14} weight="bold" />
            </MagneticButton>
          </motion.div>
        </div>
      </div>
    </>
  );
}
