import { motion } from "framer-motion";
import { Buildings } from "@phosphor-icons/react";
import { useMemo, useState } from "react";
import { Empty, ErrorNote, Segmented, Skeleton, Spot, spring } from "../components/ui";
import { clearCache, get, useAsync, type HospitalRow } from "../lib/api";
import { useControls } from "../lib/controls";
import { int } from "../lib/format";
import { PageHead } from "./common";

type Sort = "catchment" | "slow" | "wards";
export function Hospitals() {
  const { q, refresh, bump, setFocus, setPage, set } = useControls();
  const res = useAsync(() => get<{ hospitals: HospitalRow[]; note: string }>("/api/v1/hospitals", { threshold_min: q.threshold_min, scenario: q.scenario }), [q.threshold_min, q.scenario], refresh);
  const [sort, setSort] = useState<Sort>("catchment");
  const rows = useMemo(() => {
    const h = [...(res.data?.hospitals ?? [])];
    const by: Record<Sort, (a: HospitalRow, b: HospitalRow) => number> = {
      catchment: (a, b) => b.catchment_population - a.catchment_population,
      slow: (a, b) => b.p90_access_min - a.p90_access_min,
      wards: (a, b) => b.wards_served - a.wards_served,
    };
    return h.sort(by[sort]).slice(0, 20);
  }, [res.data, sort]);
  const max = Math.max(1, ...rows.map((r) => r.catchment_population));
  return (
    <>
      <PageHead title="Hospitals" lede={res.data?.note ?? "Each person is assigned to the hospital with the fastest road route to them."}>
        <Segmented tone="light" size="sm" value={q.target_min} onChange={(v) => set({ target_min: v })} options={[5, 10, 15, 20, 30].map((t) => ({ value: t, label: `${t} min` }))} />
      </PageHead>
      {res.error && <div className="mb-3"><ErrorNote message={res.error} onRetry={() => { clearCache(); bump(); }} /></div>}
      <Spot className="panel-dark rounded-[1.75rem] p-5 md:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-medium tracking-tight">Catchments, largest first</h2>
          <Segmented size="sm" value={sort} onChange={setSort} options={[{ value: "catchment", label: "Catchment" }, { value: "slow", label: "Slowest p90" }, { value: "wards", label: "Wards served" }]} />
        </div>
        <ul className="mt-4 divide-y divide-white/[0.06]">
          {!res.data && Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="my-2 h-11" />)}
          {rows.map((h, i) => {
            const within = (100 * h.within_target_population) / Math.max(1, h.catchment_population);
            return (
              <motion.li key={h.id} layout initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ ...spring, delay: i * 0.025 }}>
                <button onClick={() => { setFocus({ lat: h.lat, lon: h.lon, label: h.name }); setPage("overview"); }}
                  className="group grid w-full grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1.5 rounded-xl px-2 py-3 text-left transition-colors duration-300 hover:bg-white/[0.06] md:grid-cols-[minmax(0,1.3fr)_minmax(0,1.5fr)_5rem_5rem]">
                  <span className="flex min-w-0 items-center gap-3"><Buildings size={18} className="shrink-0 text-white/40 transition-colors group-hover:text-accent" /><span className="truncate text-sm font-medium">{h.name}{h.beds ? <span className="num ml-2 text-xs font-normal text-white/45">{h.beds} beds{h.people_per_bed ? `, ${int(h.people_per_bed)} people per bed` : ""}</span> : null}{h.trauma_level ? <span className="ml-2 rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-normal text-white/70">trauma {h.trauma_level}</span> : null}</span></span>
                  <span className="num text-right text-sm md:order-4">{h.median_access_min.toFixed(1)}<span className="text-xs text-white/45"> min</span></span>
                  <span className="relative col-span-2 h-2 overflow-hidden rounded-full bg-white/10 md:col-span-1 md:order-2">
                    <motion.span className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-accent-deep to-accent" initial={{ width: 0 }} animate={{ width: `${(h.catchment_population / max) * 100}%` }} transition={spring} />
                  </span>
                  <span className="num hidden text-right text-xs text-white/70 md:order-3 md:block">{int(h.catchment_population)}</span>
                  <span className={`num hidden text-right text-xs md:order-5 md:block ${within < 60 ? "text-accent" : "text-ok"}`}>{within.toFixed(0)}% in</span>
                </button>
              </motion.li>
            );
          })}
        </ul>
        {res.data && rows.length === 0 && <Empty title="No hospitals loaded" hint="Add a curated list in config/default.toml under hospitals.curated_csv." />}
        <p className="mt-3 text-xs text-white/50">Catchment is not capacity: no bed or occupancy data is used. "% in" is the share of the catchment within {q.threshold_min} minutes.</p>
      </Spot>
    </>
  );
}
