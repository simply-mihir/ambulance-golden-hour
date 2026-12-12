import { createContext, useContext, useMemo, useState, type ReactNode } from "react";
import type { Meta, Mode, Query, Scenario, Strategy } from "./api";

export type Page = "overview" | "siting" | "wards" | "hospitals" | "algorithms" | "assumptions";
export interface Focus { lat: number; lon: number; label: string }

interface Ctx {
  meta: Meta;
  q: Query;
  page: Page;
  focus: Focus | null;
  refresh: number;
  setPage: (p: Page) => void;
  set: (patch: Partial<{ threshold_min: number; k: number; mode: Mode; scenario: Scenario; candidate_strategy: Strategy }>) => void;
  setFocus: (f: Focus | null) => void;
  bump: () => void;
}
const C = createContext<Ctx | null>(null);

export function ControlsProvider({ meta, children }: { meta: Meta; children: ReactNode }) {
  const [q, setQ] = useState<Query>({
    threshold_min: meta.default_threshold_min, k: 3, mode: "ambulance_reach",
    scenario: meta.default_scenario, candidate_strategy: "underserved_population",
  });
  const [page, setPage] = useState<Page>("overview");
  const [focus, setFocus] = useState<Focus | null>(null);
  const [refresh, setRefresh] = useState(0);
  const value = useMemo<Ctx>(() => ({
    meta, q, page, focus, refresh, setPage, setFocus,
    set: (patch) => setQ((prev) => ({ ...prev, ...patch })),
    bump: () => setRefresh((n) => n + 1),
  }), [meta, q, page, focus, refresh]);
  return <C.Provider value={value}>{children}</C.Provider>;
}

export function useControls(): Ctx {
  const v = useContext(C);
  if (!v) throw new Error("ControlsProvider missing");
  return v;
}
