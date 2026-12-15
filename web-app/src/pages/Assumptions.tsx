import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useState } from "react";
import { ErrorNote, Segmented, Skeleton, Spot } from "../components/ui";
import { get, useAsync } from "../lib/api";
import { useControls } from "../lib/controls";
import { int } from "../lib/format";
import { PageHead } from "./common";

type Doc = "sensitivity" | "robustness";
export function Assumptions() {
  const { meta, refresh } = useControls();
  const [doc, setDoc] = useState<Doc>("robustness");
  const res = useAsync(() => get<{ markdown: string }>(`/api/v1/docs/${doc}`), [doc], refresh);
  const dq = meta.data_quality;
  const facts: [string, string][] = [
    ["Population", `${int(dq.population_represented)} people, WorldPop 2020, 100 m, placed on the nearest road node`],
    ["Road network", `${int(meta.graph_stats.nodes)} nodes, ${int(meta.graph_stats.edges)} edges, OpenStreetMap snapshot`],
    ["Hospitals", `${meta.graph_stats.hospitals} emergency hospitals: OpenStreetMap plus 14 added from their own websites; capacity is not modelled`],
    ["Wards", `${meta.graph_stats.wards} OpenStreetMap polygons; about 2.4% of people fall outside all of them`],
    ["Traffic", `Uniform multipliers: free flow ${meta.traffic_scenarios.free_flow}, normal ${meta.traffic_scenarios.normal}, peak ${meta.traffic_scenarios.peak}. Peak is an assumption`],
    ...(meta.traffic_calibration ? [["Measured traffic", `x${meta.traffic_calibration.multiplier} (middle half of trips x${meta.traffic_calibration.p25} to x${meta.traffic_calibration.p75}) from ${int(meta.traffic_calibration.trips_used)} trips: ${meta.traffic_calibration.source}. ${meta.traffic_calibration.note ?? ""}`] as [string, string]] : []),
    ["Travel time", "Road-network estimate, not a dispatch time. No call handling, turnout or live traffic"],
  ];
  return (
    <>
      <PageHead title="Assumptions" lede="Everything here is a scenario output from open data. These studies show how far the results move when an input is wrong." />
      <div className="grid gap-4 lg:grid-cols-[0.8fr_1.4fr]">
        <Spot className="panel-dark self-start rounded-[1.75rem] p-6">
          <h2 className="text-lg font-medium tracking-tight">Inputs</h2>
          <dl className="mt-3 divide-y divide-white/[0.07]">
            {facts.map(([k, v]) => (
              <div key={k} className="py-3 transition-colors hover:text-white"><dt className="text-[11px] uppercase tracking-[0.14em] text-white/45">{k}</dt><dd className="mt-1 text-sm leading-relaxed text-white/80">{v}</dd></div>
            ))}
          </dl>
        </Spot>
        <Spot className="panel-dark rounded-[1.75rem] p-6">
          <Segmented size="sm" value={doc} onChange={setDoc} options={[{ value: "robustness", label: "Robustness" }, { value: "sensitivity", label: "Sensitivity" }]} />
          <div className="mt-4 text-sm leading-relaxed text-white/80 [&_h2]:mt-6 [&_h2]:text-lg [&_h2]:font-medium [&_h2]:text-white [&_h3]:mt-4 [&_h3]:font-medium [&_h3]:text-white [&_p]:mt-2 [&_strong]:text-white [&_code]:rounded [&_code]:bg-white/10 [&_code]:px-1 [&_code]:text-[12px]">
            {res.error && <ErrorNote message={res.error} />}
            {!res.data && !res.error && <Skeleton className="h-64" />}
            {res.data && (
              <ReactMarkdown remarkPlugins={[remarkGfm]}
                components={{
                  table: ({ children }) => <div className="mt-3 overflow-x-auto"><table className="num w-full text-[12.5px]">{children}</table></div>,
                  th: ({ children }) => <th className="border-b border-white/15 px-2 py-1.5 text-right text-[10px] font-medium uppercase tracking-wider text-white/50 first:text-left">{children}</th>,
                  td: ({ children }) => <td className="border-b border-white/[0.06] px-2 py-1.5 text-right first:text-left">{children}</td>,
                  tr: ({ children }) => <tr className="transition-colors hover:bg-white/[0.05]">{children}</tr>,
                  h1: () => null,
                }}>
                {res.data.markdown}
              </ReactMarkdown>
            )}
          </div>
        </Spot>
      </div>
    </>
  );
}
