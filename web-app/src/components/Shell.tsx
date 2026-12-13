import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  Bell, Cpu, FirstAidKit, Gauge, Info, MapPinArea, SquaresFour, Users, ArrowSquareOut, Lightning, Equals, Car, FileText, Stethoscope, LinkSimple, Moon, Sun, Check,
} from "@phosphor-icons/react";
import { useControls, type Page } from "../lib/controls";
import type { Scenario } from "../lib/api";
import { LiveDot, spring } from "./ui";
import { int } from "../lib/format";

const PAGES: { id: Page; label: string; Icon: typeof Gauge }[] = [
  { id: "overview", label: "Overview", Icon: SquaresFour },
  { id: "siting", label: "Station siting", Icon: MapPinArea },
  { id: "wards", label: "Wards", Icon: Users },
  { id: "hospitals", label: "Hospitals", Icon: FirstAidKit },
  { id: "capability", label: "Capability", Icon: Stethoscope },
  { id: "algorithms", label: "Algorithms", Icon: Cpu },
  { id: "report", label: "Report", Icon: FileText },
  { id: "assumptions", label: "Assumptions", Icon: Info },
];
const SCEN: { id: Scenario; Icon: typeof Gauge; label: string }[] = [
  { id: "free_flow", Icon: Lightning, label: "Free flow" },
  { id: "normal", Icon: Equals, label: "Normal traffic" },
  { id: "peak", Icon: Car, label: "Peak traffic" },
  { id: "measured", Icon: Gauge, label: "Measured traffic (calibrated from observed trips)" },
];

function Logo({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect width="32" height="32" rx="9" fill="currentColor" />
      <path d="M16 8.5v15M8.5 16h15" fill="none" stroke="var(--logo-fg, #fff)" strokeWidth="3.4" strokeLinecap="round" />
      </svg>
  );
}

function Notifications() {
  const { meta } = useControls();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const off = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    window.addEventListener("mousedown", off);
    return () => window.removeEventListener("mousedown", off);
  }, [open]);
  const q = meta.data_quality;
  const notes = [
    { t: "Travel times are estimates", d: "Road-network times under an assumed congestion multiplier, not measured response times." },
    { t: "Outer ring is under-covered", d: "Hospitals just beyond the 18 km extract are not modelled, so edge coverage reads low." },
    { t: `${int(q.population_not_in_network ?? 0)} people off the road network`, d: "Residents farther than 2 km from a mapped road are excluded from totals." },
  ];
  return (
    <div ref={ref} className="relative">
      <button onClick={() => setOpen((o) => !o)} aria-label="Data notes" className="press relative grid size-9 place-items-center rounded-full bg-ink/5 ring-1 ring-ink/10 hover:bg-ink hover:text-white">
        <Bell size={17} weight="regular" />
        <span className="absolute right-1.5 top-1.5 size-2 rounded-full bg-accent ring-2 ring-frame" />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div initial={{ opacity: 0, y: -6, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -6, scale: 0.97 }} transition={spring}
            className="panel-dark absolute right-0 top-11 w-80 rounded-2xl p-4 text-sm">
            <p className="mb-2 text-xs font-medium uppercase tracking-widest text-white/50">Read before sharing numbers</p>
            <ul className="divide-y divide-white/10">
              {notes.map((n) => (
                <li key={n.t} className="py-2.5"><p className="font-medium">{n.t}</p><p className="mt-0.5 text-xs text-white/55">{n.d}</p></li>
              ))}
            </ul>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const { page, setPage: go, q, set, meta, setFocus, theme, setTheme } = useControls();
  const [copied, setCopied] = useState(false);
  const setPage = (p: Page) => { setFocus(null); go(p); };
  return (
    <div className="mx-auto w-full max-w-[1400px] px-3 pb-10 pt-5 sm:px-6">
      <div className="no-print mb-5 flex items-center justify-between px-1 text-white">
        <div className="flex items-center gap-3">
          <Logo className="size-9 text-accent" />
          <span className="text-2xl font-medium tracking-tight">GoldenHour</span>
        </div>
        <div className="hidden items-center gap-3 sm:flex">
          <LiveDot />
          <span className="text-sm text-white/70">{meta.city} · {int(meta.data_quality.population_represented)} people · {meta.graph_stats.hospitals} hospitals</span>
        </div>
      </div>

      <div className="frame relative rounded-[2rem] p-3 shadow-[0_40px_80px_-30px_rgba(0,0,0,0.7)] sm:p-5">
        <header className="no-print flex flex-wrap items-center gap-3 lg:flex-nowrap">
          <Logo className="hidden size-9 text-ink [--logo-fg:var(--frame-from)] sm:block" />
          <nav className="order-3 flex w-full gap-1 overflow-x-auto pb-1 lg:order-none lg:w-auto lg:pb-0" aria-label="Sections">
            {PAGES.map(({ id, label }) => (
              <button key={id} onClick={() => setPage(id)} aria-current={page === id ? "page" : undefined}
                className={`press relative shrink-0 rounded-full px-4 py-2 text-sm font-medium ${page === id ? "text-white" : "text-ink/80 hover:bg-ink/8 hover:text-ink"}`}>
                {page === id && <motion.span layoutId="nav-pill" transition={spring} className="absolute inset-0 rounded-full bg-accent shadow-[0_8px_18px_-8px_rgba(82,27,26,0.9)]" />}
                <span className="relative">{label}</span>
              </button>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <div className="flex items-center gap-0.5 rounded-full bg-ink/5 p-1 ring-1 ring-ink/10" role="radiogroup" aria-label="Traffic scenario">
              {SCEN.filter(({ id }) => id in meta.traffic_scenarios).map(({ id, Icon, label }) => (
                <button key={id} role="radio" aria-checked={q.scenario === id} title={`${label} (x${meta.traffic_scenarios[id]})`} onClick={() => set({ scenario: id })}
                  className={`press relative grid size-8 place-items-center rounded-full ${q.scenario === id ? "text-white" : "text-ink/60 hover:text-ink"}`}>
                  {q.scenario === id && <motion.span layoutId="scen-pill" transition={spring} className="absolute inset-0 rounded-full bg-ink" />}
                  <Icon size={16} weight="bold" className="relative" />
                </button>
              ))}
            </div>
            <button aria-label="Copy link to this view" title="Copy a link to this exact view" onClick={() => { void navigator.clipboard.writeText(window.location.href).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1800); }); }}
              className="press relative grid size-9 place-items-center rounded-full bg-ink/5 ring-1 ring-ink/10 hover:bg-ink hover:text-white">
              {copied ? <Check size={17} weight="bold" className="text-ok" /> : <LinkSimple size={17} />}
              <span role="status" className={`pointer-events-none absolute -bottom-8 right-0 whitespace-nowrap rounded-lg bg-ink px-2.5 py-1 text-xs font-medium text-white transition duration-300 ${copied ? "translate-y-0 opacity-100" : "-translate-y-1 opacity-0"}`}>Link copied</span>
            </button>
            <button aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`} title="Toggle dark mode" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              className="press grid size-9 place-items-center rounded-full bg-ink/5 ring-1 ring-ink/10 hover:bg-ink hover:text-white">
              {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
            </button>
            <Notifications />
          </div>
        </header>

        <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-[3.25rem_1fr]">
          <aside className="no-print hidden flex-col items-center gap-2 md:flex" aria-label="Quick navigation">
            {PAGES.map(({ id, label, Icon }) => (
              <button key={id} onClick={() => setPage(id)} aria-label={label}
                className={`press group relative grid size-11 place-items-center rounded-full ring-1 ${page === id ? "bg-ink text-white ring-ink" : "bg-ink/5 text-ink/70 ring-ink/10 hover:bg-ink hover:text-white"}`}>
                <Icon size={18} weight={page === id ? "fill" : "regular"} />
                <span className="pointer-events-none absolute left-14 z-20 translate-x-[-6px] whitespace-nowrap rounded-lg bg-ink px-2.5 py-1 text-xs font-medium text-white opacity-0 transition duration-300 group-hover:translate-x-0 group-hover:opacity-100">{label}</span>
              </button>
            ))}
            <a href="/" title="Original HTML dashboard" aria-label="Open original dashboard"
              className="press group relative mt-auto grid size-11 place-items-center rounded-full bg-ink/5 text-ink/70 ring-1 ring-ink/10 hover:bg-accent hover:text-white">
              <ArrowSquareOut size={18} />
              <span className="pointer-events-none absolute left-14 z-20 translate-x-[-6px] whitespace-nowrap rounded-lg bg-ink px-2.5 py-1 text-xs font-medium text-white opacity-0 transition duration-300 group-hover:translate-x-0 group-hover:opacity-100">Original dashboard</span>
            </a>
          </aside>
          <main className="min-w-0">
            <motion.div key={page} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}>
              {children}
            </motion.div>
          </main>
        </div>
      </div>
      <p className="no-print mt-4 px-2 text-center text-xs text-white/40">Road data &copy; OpenStreetMap contributors. Population: WorldPop (CC BY 4.0). A planning aid, not a dispatch system.</p>
    </div>
  );
}
