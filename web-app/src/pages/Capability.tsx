import { motion } from "framer-motion";
import { CheckCircle, MapPinArea, Warning, XCircle } from "@phosphor-icons/react";
import { useMemo, useState } from "react";
import { CoverageMap } from "../components/CoverageMap";
import { CountUp, Empty, ErrorNote, Segmented, Skeleton, Spot, spring } from "../components/ui";
import { get, post, useAsync, type CapabilityCheck, type CapabilityCoverage, type CapabilityHospital, type Emergency, type Evidence } from "../lib/api";
import { useControls } from "../lib/controls";
import { int } from "../lib/format";
import { PageHead } from "./common";

const LEVEL_NOTE: Record<Evidence, string> = {
  confirmed: "Only hospitals confirmed in a curated capability file",
  tagged: "Plus OpenStreetMap speciality tags",
  name: "Plus what the facility name says",
  probable: "Plus large hospitals assumed to offer a wide range",
};

export function Capability() {
  const { q, meta, set, refresh, focus, setFocus } = useControls();
  const cov = useAsync(
    () => get<CapabilityCoverage>("/api/v1/capability/coverage", { threshold_min: q.target_min, scenario: q.scenario, min_evidence: q.evidence }),
    [q.target_min, q.scenario, q.evidence], refresh);
  const hosp = useAsync(
    () => get<{ hospitals: CapabilityHospital[]; count: number }>("/api/v1/capability/hospitals", { emergency: q.emergency, min_evidence: q.evidence }),
    [q.emergency, q.evidence], refresh);
  const [pt, setPt] = useState<{ lat: number; lon: number } | null>(null);
  const check = useAsync(
    () => (pt ? post<CapabilityCheck>("/api/v1/capability/check", { ...pt, emergency: q.emergency, scenario: q.scenario, min_evidence: q.evidence }) : Promise.resolve(null)),
    [pt?.lat, pt?.lon, q.emergency, q.scenario, q.evidence], refresh);

  const rows = cov.data?.emergencies ?? [];
  const cur = rows.find((r) => r.emergency === q.emergency);
  const general = rows.find((r) => r.emergency === "general");
  const capable = useMemo(() => (hosp.data?.hospitals ?? []).filter((h) => h.capable), [hosp.data]);
  const label = meta.emergencies[q.emergency];

  return (
    <>
      <PageHead title="Emergency capability" lede="The nearest hospital is not always the right one. Each emergency needs specific services; this page shows who can treat what, and how far people are from one that can.">
        <Segmented tone="light" size="sm" value={q.target_min} onChange={(v) => set({ target_min: v })} options={meta.thresholds_min.map((t) => ({ value: t, label: `${t} min` }))} />
      </PageHead>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Segmented tone="light" size="sm" value={q.emergency} onChange={(v: Emergency) => set({ emergency: v })}
          options={(Object.keys(meta.emergencies) as Emergency[]).map((e) => ({ value: e, label: meta.emergencies[e], title: meta.emergencies[e] }))} />
        <div className="flex items-center gap-1.5" title="How weak the evidence may be before a hospital stops counting as able to treat this emergency.">
          <span className="hidden text-[11px] font-medium uppercase tracking-wider text-ink/50 sm:inline">Evidence</span>
          <Segmented tone="light" size="sm" value={q.evidence} onChange={(v: Evidence) => set({ evidence: v })}
            options={meta.evidence_levels.map((v) => ({ value: v, label: v, title: LEVEL_NOTE[v] }))} />
        </div>
      </div>
      {(cov.error || hosp.error) && <div className="mb-3"><ErrorNote message={(cov.error ?? hosp.error)!} /></div>}

      <div className="grid gap-4 lg:grid-cols-[1.1fr_1fr]">
        <div className="flex flex-col gap-4">
          <div className="relative isolate h-[380px] overflow-hidden rounded-[1.75rem] bg-[#d7d6d4] lg:h-[460px]">
            <CoverageMap className="size-full" cells={[]} hospitals={capable} sites={[]} threshold={q.threshold_min} center={meta.center}
              focus={pt ? { lat: pt.lat, lon: pt.lon, label: "Patient" } : focus} onPick={(lat, lon) => { setPt({ lat, lon }); setFocus(null); }} />
            <span className="glass pointer-events-none absolute left-3 top-3 z-[500] rounded-full px-3 py-1 text-xs font-medium">
              Showing the {capable.length} that can treat: {label.toLowerCase()}
            </span>
          </div>
          <Spot className="panel-dark rounded-[1.75rem] p-5 md:p-6" aria-live="polite">
            <h2 className="text-lg font-medium tracking-tight">Check a patient location</h2>
            {!pt && <Empty title="Click the map to place a patient" hint="You will see whether the nearest hospital can treat this emergency, and if not, where to go instead." />}
            {pt && !check.data && !check.error && <Skeleton className="mt-3 h-24" />}
            {check.error && <div className="mt-3"><ErrorNote message={check.error} /></div>}
            {check.data && (
              <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={spring} className="mt-3">
                <p className="flex items-start gap-2 text-sm font-medium">
                  {check.data.extra_minutes === 0 || check.data.verdict.startsWith("The nearest hospital can") ? <CheckCircle size={20} weight="fill" className="mt-0.5 shrink-0 text-ok" /> : <XCircle size={20} weight="fill" className="mt-0.5 shrink-0 text-accent" />}
                  {check.data.verdict}
                </p>
                <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
                  <div><dt className="text-[11px] uppercase tracking-wider text-white/45">Nearest of any kind</dt><dd className="mt-0.5">{check.data.nearest_any?.name ?? "none in range"} <span className="num text-white/55">{check.data.nearest_any ? `${check.data.nearest_any.minutes} min` : ""}</span></dd></div>
                  <div><dt className="text-[11px] uppercase tracking-wider text-white/45">Nearest that can treat</dt><dd className="mt-0.5">{check.data.nearest_capable?.name ?? "none within 60 min"} <span className="num text-white/55">{check.data.nearest_capable ? `${check.data.nearest_capable.minutes} min` : ""}</span></dd></div>
                </dl>
                {[check.data.nearest_capable, check.data.nearest_any].filter((x, i, arr) => x && x.notice && arr.findIndex((y) => y?.name === x.name) === i).map((x) => (
                  <p key={x!.name} className="mt-2 flex items-start gap-1.5 text-xs text-warn" role="note">
                    <Warning size={13} weight="fill" className="mt-px shrink-0" aria-hidden="true" /><span><strong className="font-medium">{x!.name}:</strong> {x!.notice}</span>
                  </p>
                ))}
                {check.data.missing_at_nearest.length > 0 && <p className="mt-2 text-xs text-white/55">Missing at the nearest: {check.data.missing_at_nearest.join("; ")}.</p>}
              </motion.div>
            )}
          </Spot>
        </div>

        <div className="flex flex-col gap-4">
          <Spot className="panel-dark rounded-[1.75rem] p-5 md:p-6">
            {cur && general ? (
              <>
                <p className="text-[11px] uppercase tracking-[0.14em] text-white/45">Within {q.target_min} min of a hospital that can treat</p>
                <div className="mt-1 flex items-baseline gap-3">
                  <span className="text-5xl font-medium tracking-tight"><CountUp value={cur.covered_pct} decimals={1} suffix="%" /></span>
                  <span className="text-sm text-white/60">{label.toLowerCase()}</span>
                </div>
                <p className="mt-2 text-sm text-white/70">
                  {int(cur.people_beyond)} people are beyond that, {cur.gap_vs_general_pp.toFixed(1)} points more than for any emergency ({general.covered_pct.toFixed(1)}%).
                  Core area: <span className="num">{cur.core_covered_pct.toFixed(1)}%</span>. {cur.capable_hospitals} of {cov.data?.hospitals_in_network} hospitals qualify.
                </p>
                <p className="mt-2 text-xs text-white/50">{cur.why}</p>
                <div className="mt-4 rounded-2xl bg-white/[0.04] p-3">
                  <p className="text-[11px] uppercase tracking-wider text-white/45">How much the answer depends on evidence</p>
                  <ul className="mt-2 grid grid-cols-4 gap-2 text-center">
                    {meta.evidence_levels.map((v) => (
                      <li key={v} title={LEVEL_NOTE[v]} className={`rounded-xl px-1 py-2 ${v === q.evidence ? "bg-white/10 ring-1 ring-white/20" : ""}`}>
                        <span className="num block text-lg font-medium">{cur.by_evidence_pct[v].toFixed(1)}%</span>
                        <span className="block text-[11px] text-white/50">{v}</span>
                      </li>
                    ))}
                  </ul>
                  <p className="mt-2 text-xs text-white/50">A wide spread means the hospital list is not verified enough to be precise: supply a curated capability file to narrow it.</p>
                </div>
              </>
            ) : <Skeleton className="h-52" />}
          </Spot>

          <Spot className="panel-dark rounded-[1.75rem] p-5 md:p-6">
            <h2 className="text-lg font-medium tracking-tight">All emergency types</h2>
            <p className="mt-1 text-xs text-white/50">Bar: at the chosen evidence level. White tick: counting only tags and names, without assuming large hospitals offer everything.</p>
            <ul className="mt-3 divide-y divide-white/[0.06]">
              {!cov.data && Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="my-2 h-9" />)}
              {rows.map((r) => (
                <li key={r.emergency}>
                  <button onClick={() => set({ emergency: r.emergency })} aria-pressed={r.emergency === q.emergency}
                    className={`group grid w-full grid-cols-[9.5rem_1fr_3.5rem] items-center gap-3 rounded-xl px-2 py-2.5 text-left transition-colors duration-300 hover:bg-white/[0.06] ${r.emergency === q.emergency ? "bg-white/[0.06]" : ""}`}>
                    <span className="truncate text-sm">{r.label}</span>
                    <span className="relative h-2 overflow-hidden rounded-full bg-white/10">
                      <motion.span className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-accent-deep to-accent" initial={{ width: 0 }} animate={{ width: `${r.covered_pct}%` }} transition={spring} />
                      <span title={`With name evidence only: ${r.by_evidence_pct.name.toFixed(1)}%`} className="absolute inset-y-0 w-0.5 bg-white" style={{ left: `${Math.min(99, r.by_evidence_pct.name)}%` }} />
                    </span>
                    <span className="num text-right text-sm">{r.covered_pct.toFixed(0)}%</span>
                  </button>
                </li>
              ))}
            </ul>
          </Spot>
        </div>
      </div>

      <Spot className="panel-dark mt-4 rounded-[1.75rem] p-5 md:p-6">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-lg font-medium tracking-tight">Who can treat: {label.toLowerCase()}</h2>
          <p className="text-xs text-white/50">{hosp.data ? `${hosp.data.count} of ${hosp.data.hospitals.length} hospitals` : ""}</p>
        </div>
        <ul className="mt-3 max-h-[420px] divide-y divide-white/[0.06] overflow-y-auto pr-1">
          {!hosp.data && Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="my-2 h-10" />)}
          {(hosp.data?.hospitals ?? []).map((h) => (
            <li key={h.id} className="grid grid-cols-[1.25rem_1fr] gap-x-3 gap-y-1 py-2.5">
              {h.capable ? <CheckCircle size={18} weight="fill" className="text-ok" aria-label="Can treat" /> : <XCircle size={18} weight="fill" className="text-white/25" aria-label="Cannot be assumed to treat" />}
              <div className="min-w-0">
                <button onClick={() => setFocus({ lat: h.lat, lon: h.lon, label: h.name })} className="flex items-center gap-2 text-left text-sm font-medium hover:text-accent">
                  <span className="truncate">{h.name}</span><MapPinArea size={14} className="shrink-0 opacity-50" />
                </button>
                <p className="mt-0.5 text-xs text-white/50">
                  {h.facility_class.replace("_", " ")}
                  {!h.capable && h.missing.length > 0 && <> &middot; missing: {h.missing.join("; ")}</>}
                </p>
                {h.notice && (
                  <p className="mt-1 flex items-start gap-1.5 text-xs text-warn" role="note">
                    <Warning size={13} weight="fill" className="mt-px shrink-0" aria-hidden="true" />{h.notice}
                  </p>
                )}
                {Object.keys(h.capabilities).length > 0 && (
                  <p className="mt-1 flex flex-wrap gap-1">
                    {Object.entries(h.capabilities).map(([c, ev]) => (
                      <span key={c} title={`Evidence: ${ev}`} className={`rounded-full px-2 py-0.5 text-[10px] ${ev === "probable" ? "bg-white/5 text-white/45" : ev === "name" ? "bg-white/10 text-white/70" : "bg-ok/20 text-ok"}`}>{c}</span>
                    ))}
                  </p>
                )}
              </div>
            </li>
          ))}
        </ul>
        {cov.data && cov.data.excluded_facilities.length > 0 && (
          <details className="mt-4 text-sm">
            <summary className="cursor-pointer text-white/70 hover:text-white">{cov.data.excluded_facilities.length} listed facilities cannot receive an emergency patient and are left out</summary>
            <ul className="mt-2 grid gap-x-6 gap-y-1 text-xs text-white/55 md:grid-cols-2">
              {cov.data.excluded_facilities.map((f) => <li key={f.id}>{f.name} <span className="text-white/35">({f.class.replace("_", " ")})</span></li>)}
            </ul>
          </details>
        )}
        <p className="mt-4 text-xs text-white/45">{cov.data?.note}</p>
      </Spot>
    </>
  );
}
