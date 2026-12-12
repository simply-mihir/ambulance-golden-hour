import { ArrowsClockwise, DownloadSimple, Minus, Plus } from "@phosphor-icons/react";
import type { ReactNode } from "react";
import { clearCache, type Strategy, type Ward } from "../lib/api";
import { useControls } from "../lib/controls";
import { Segmented } from "../components/ui";

export function PageHead({ title, lede, children }: { title: string; lede?: string; children?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
      <div className="min-w-0">
        <h1 className="text-3xl font-medium tracking-tight text-ink md:text-4xl">{title}</h1>
        {lede && <p className="mt-1.5 max-w-[62ch] text-sm leading-relaxed text-muted">{lede}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  );
}

const STRATS: { value: Strategy; label: string; title: string }[] = [
  { value: "underserved_population", label: "Most people", title: "Maximise people newly covered" },
  { value: "equity_weighted", label: "Equity", title: "Favour poorly covered wards" },
  { value: "top_population_nodes", label: "Densest", title: "Most populous gaps first" },
  { value: "core_underserved", label: "Core", title: "Only site stations inside the core radius" },
];

export function Controls({ onExport }: { onExport?: () => void }) {
  const { q, set, meta, bump } = useControls();
  return (
    <>
      <div className={`flex items-center gap-1 rounded-full bg-ink/5 p-1 ring-1 ring-ink/10 ${q.mode === "hospital_access" ? "opacity-50" : ""}`} aria-label="New stations"
        title={q.mode === "hospital_access" ? "Stations are ambulance bases, so they do not change hospital access. Switch to Reach." : undefined}>
        <button aria-label="Fewer stations" onClick={() => set({ k: Math.max(0, q.k - 1) })} className="press grid size-8 place-items-center rounded-full text-ink/70 hover:bg-ink hover:text-white"><Minus size={14} weight="bold" /></button>
        <span className="num min-w-[4.2rem] text-center text-sm font-medium text-ink">+{q.k} stations</span>
        <button aria-label="More stations" onClick={() => set({ k: Math.min(meta.max_k, q.k + 1) })} className="press grid size-8 place-items-center rounded-full text-ink/70 hover:bg-ink hover:text-white"><Plus size={14} weight="bold" /></button>
      </div>
      <Segmented tone="light" size="sm" value={q.candidate_strategy} options={STRATS} onChange={(v) => set({ candidate_strategy: v })} />
      <Segmented tone="light" size="sm" value={q.mode} onChange={(v) => set({ mode: v })}
        options={[{ value: "ambulance_reach", label: "Reach", title: "Time from the nearest ambulance base to each home" }, { value: "hospital_access", label: "Access", title: "Time from each home to the nearest hospital" }]} />
      <div className="flex items-center gap-1.5" title="Minutes of call handling and crew turnout. Travel budget = target minus delay.">
        <span className="hidden text-[11px] font-medium uppercase tracking-wider text-ink/50 sm:inline">Dispatch</span>
        <Segmented tone="light" size="sm" value={q.delay_min} onChange={(v) => set({ delay_min: v })} options={meta.dispatch_delay_options_min.map((d) => ({ value: d, label: `${d}m`, title: `${d} minute dispatch delay` }))} />
      </div>
      <div className="flex items-center gap-1.5" title="Chance that the nearest ambulance base is already out on another call. A call then goes to the next-nearest base.">
        <span className="hidden text-[11px] font-medium uppercase tracking-wider text-ink/50 sm:inline">Busy</span>
        <Segmented tone="light" size="sm" value={q.busy_pct} onChange={(v) => set({ busy_pct: v })} options={meta.busy_options_pct.map((b) => ({ value: b, label: `${b}%`, title: `${b}% of the time each base is busy` }))} />
      </div>
      <button onClick={() => { clearCache(); bump(); }} className="press inline-flex items-center gap-1.5 rounded-full bg-ink px-4 py-2 text-xs font-medium text-white hover:bg-accent">
        Refresh <ArrowsClockwise size={14} weight="bold" />
      </button>
      {onExport && (
        <button onClick={onExport} aria-label="Export wards as CSV" title="Export wards as CSV" className="press grid size-9 place-items-center rounded-full bg-ink text-white hover:bg-accent"><DownloadSimple size={16} weight="bold" /></button>
      )}
    </>
  );
}

/** Quote a text cell and defuse spreadsheet formulas ("=", "+", "-", "@" prefixes). */
const csvText = (v: string): string => JSON.stringify(/^[=+\-@\t\r]/.test(v) ? `'${v}` : v);

export function exportWards(wards: Ward[]): void {
  const head = ["ward", "people", "covered", "beyond_target", "coverage_pct", "mean_min", "p90_min"];
  const rows = wards.map((w) => [csvText(w.ward), w.total_population, w.covered_population, w.uncovered_population, w.coverage_pct, w.avg_response_min, w.p90_response_min].join(","));
  const url = URL.createObjectURL(new Blob([[head.join(","), ...rows].join("\n")], { type: "text/csv" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: "goldenhour_wards.csv" });
  a.click();
  URL.revokeObjectURL(url);
}
