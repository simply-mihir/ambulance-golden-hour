import { motion } from "framer-motion";
import { ArrowDown, ArrowUp, MagnifyingGlass } from "@phosphor-icons/react";
import { useMemo, useState } from "react";
import { Empty, ErrorNote, Skeleton, Spot, spring } from "../components/ui";
import { clearCache, type Ward } from "../lib/api";
import { useControls } from "../lib/controls";
import { int } from "../lib/format";
import { useWards } from "../lib/hooks";
import { Controls, PageHead, exportWards } from "./common";

type Key = "ward" | "total_population" | "coverage_pct" | "avg_response_min" | "p90_response_min" | "uncovered_population";
const COLS: { key: Key; label: string; num?: boolean }[] = [
  { key: "ward", label: "Ward" }, { key: "total_population", label: "People", num: true }, { key: "coverage_pct", label: "Coverage", num: true },
  { key: "avg_response_min", label: "Mean min", num: true }, { key: "p90_response_min", label: "p90 min", num: true }, { key: "uncovered_population", label: "Beyond target", num: true },
];

export function Wards() {
  const { setFocus, setPage, bump } = useControls();
  const w = useWards();
  const [sort, setSort] = useState<{ key: Key; dir: 1 | -1 }>({ key: "uncovered_population", dir: -1 });
  const [text, setText] = useState("");
  const [page, setP] = useState(0);
  const rows = useMemo(() => {
    const f = (w.data ?? []).filter((r) => r.ward.toLowerCase().includes(text.toLowerCase()));
    return f.sort((a, b) => (a[sort.key] > b[sort.key] ? 1 : -1) * sort.dir);
  }, [w.data, sort, text]);
  const size = 15;
  const view = rows.slice(page * size, page * size + size);
  const pages = Math.max(1, Math.ceil(rows.length / size));
  const toggle = (key: Key) => { setSort((s) => ({ key, dir: s.key === key ? (s.dir === 1 ? -1 : 1) : -1 })); setP(0); };
  return (
    <>
      <PageHead title="Wards and equity" lede="OpenStreetMap ward polygons. People outside every polygon are left out of the ranking, not hidden from the totals."><Controls onExport={w.data ? () => exportWards(w.data as Ward[]) : undefined} /></PageHead>
      {w.error && <div className="mb-3"><ErrorNote message={w.error} onRetry={() => { clearCache(); bump(); }} /></div>}
      <Spot className="panel-dark rounded-[1.75rem] p-5 md:p-6">
        <label className="relative block max-w-sm">
          <span className="sr-only">Filter wards by name</span>
          <MagnifyingGlass size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-white/40" />
          <input value={text} onChange={(e) => { setText(e.target.value); setP(0); }} placeholder="Filter by ward name"
            className="w-full rounded-full bg-white/6 py-2.5 pl-10 pr-4 text-sm text-white outline-none ring-1 ring-white/10 transition placeholder:text-white/35 focus:ring-accent" />
        </label>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
            <thead>
              <tr className="border-b border-white/10 text-left text-[10px] uppercase tracking-[0.14em] text-white/45">
                {COLS.map((c) => (
                  <th key={c.key} className={`pb-2 font-medium ${c.num ? "text-right" : ""}`}>
                    <button onClick={() => toggle(c.key)} className="inline-flex items-center gap-1 uppercase tracking-[0.14em] hover:text-white">
                      {c.label}{sort.key === c.key && (sort.dir === 1 ? <ArrowUp size={10} weight="bold" /> : <ArrowDown size={10} weight="bold" />)}
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.06]">
              {!w.data && Array.from({ length: 8 }, (_, i) => <tr key={i}><td colSpan={6}><Skeleton className="my-1.5 h-8" /></td></tr>)}
              {view.map((r, i) => (
                <motion.tr key={r.ward_id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ ...spring, delay: i * 0.02 }}
                  onClick={() => { setFocus({ lat: r.lat, lon: r.lon, label: r.ward }); setPage("overview"); }}
                  className="cursor-pointer transition-colors duration-300 hover:bg-white/[0.06]" title="Show on the overview map">
                  <td className="py-2.5 pr-3 font-medium">{r.ward}</td>
                  <td className="num py-2.5 text-right text-white/75">{int(r.total_population)}</td>
                  <td className="py-2.5">
                    <span className="ml-auto flex w-36 items-center justify-end gap-2">
                      <span className="relative h-1.5 w-20 overflow-hidden rounded-full bg-white/12"><span className={`absolute inset-y-0 left-0 rounded-full ${r.coverage_pct < 50 ? "bg-accent" : r.coverage_pct < 80 ? "bg-rose" : "bg-ok"}`} style={{ width: `${r.coverage_pct}%` }} /></span>
                      <span className="num w-9 text-right text-xs">{r.coverage_pct.toFixed(0)}%</span>
                    </span>
                  </td>
                  <td className="num py-2.5 text-right text-white/75">{r.avg_response_min.toFixed(1)}</td>
                  <td className="num py-2.5 text-right text-white/75">{r.p90_response_min.toFixed(1)}</td>
                  <td className="num py-2.5 text-right">{int(r.uncovered_population)}</td>
                </motion.tr>
              ))}
            </tbody>
          </table>
          {w.data && rows.length === 0 && <Empty title="No ward matches" hint={`Nothing is named like "${text}". Try fewer letters.`} />}
        </div>
        <div className="mt-4 flex items-center justify-between text-xs text-white/55">
          <span className="num">{int(rows.length)} wards</span>
          <div className="flex items-center gap-2">
            <button disabled={page === 0} onClick={() => setP(page - 1)} className="press rounded-full bg-white/8 px-3 py-1.5 hover:bg-white/15 disabled:opacity-30">Previous</button>
            <span className="num">{page + 1} / {pages}</span>
            <button disabled={page >= pages - 1} onClick={() => setP(page + 1)} className="press rounded-full bg-white/8 px-3 py-1.5 hover:bg-white/15 disabled:opacity-30">Next</button>
          </div>
        </div>
      </Spot>
    </>
  );
}
