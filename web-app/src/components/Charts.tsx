import { motion } from "framer-motion";
import { memo, useId, useState } from "react";
import { clamp } from "../lib/format";

interface SparkProps {
  points: { x: number; y: number }[];
  yDomain?: [number, number];
  activeX?: number;
  onPick?: (x: number) => void;
  format: (p: { x: number; y: number }) => string;
  height?: number;
}

/** Hand-rolled SVG sparkline with a hover crosshair and clickable points. */
export const Sparkline = memo(function Sparkline({ points, yDomain, activeX, onPick, format, height = 64 }: SparkProps) {
  const gid = useId();
  const [hover, setHover] = useState<number | null>(null);
  const w = 200;
  const xs = points.map((p) => p.x);
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const ys = points.map((p) => p.y);
  const [y0, y1] = yDomain ?? [Math.min(...ys), Math.max(...ys)];
  const px = (x: number) => 6 + ((x - x0) / Math.max(1e-9, x1 - x0)) * (w - 12);
  const py = (y: number) => height - 8 - ((y - y0) / Math.max(1e-9, y1 - y0)) * (height - 16);
  const d = points.map((p, i) => `${i ? "L" : "M"}${px(p.x).toFixed(1)},${py(p.y).toFixed(1)}`).join(" ");
  const shown = hover ?? activeX ?? null;
  const sp = points.find((p) => p.x === shown) ?? null;
  return (
    <div className="relative">
      <svg viewBox={`0 0 ${w} ${height}`} className="block w-full overflow-visible rounded focus-visible:outline-2 focus-visible:outline-accent" role="slider" tabIndex={0}
        aria-label="Chart. Use left and right arrow keys to read values, Enter to select." aria-valuetext={sp ? format(sp) : "no point selected"}
        onFocus={() => hover === null && setHover(activeX ?? points[0].x)}
        onBlur={() => setHover(null)}
        onKeyDown={(e) => {
          const i = points.findIndex((p) => p.x === (hover ?? activeX ?? points[0].x));
          if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
            e.preventDefault();
            setHover(points[clamp(i + (e.key === "ArrowRight" ? 1 : -1), 0, points.length - 1)].x);
          } else if (e.key === "Enter" && hover !== null) onPick?.(hover);
        }}
        onMouseMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          const rel = clamp((e.clientX - r.left) / r.width, 0, 1) * w;
          const nearest = points.reduce((a, b) => (Math.abs(px(b.x) - rel) < Math.abs(px(a.x) - rel) ? b : a));
          setHover(nearest.x);
        }}
        onMouseLeave={() => setHover(null)}
        onClick={() => hover !== null && onPick?.(hover)}
        style={{ cursor: onPick ? "pointer" : "default" }}>
        <defs>
          <linearGradient id={gid} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="#e0474f" stopOpacity="0.45" />
            <stop offset="1" stopColor="#e0474f" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={`${d} L${px(x1)},${height} L${px(x0)},${height} Z`} fill={`url(#${gid})`} />
        <motion.path d={d} fill="none" stroke="#f3f2f1" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"
          initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.1, ease: [0.16, 1, 0.3, 1] }} />
        {sp && (
          <g>
            <line x1={px(sp.x)} x2={px(sp.x)} y1="0" y2={height} stroke="rgba(255,255,255,.35)" strokeDasharray="2 3" />
            <circle cx={px(sp.x)} cy={py(sp.y)} r="4.2" fill="#e0474f" stroke="#fff" strokeWidth="1.6" />
          </g>
        )}
      </svg>
      <div className="num pointer-events-none mt-1 h-4 text-[11px] text-white/70">{sp ? format(sp) : " "}</div>
    </div>
  );
});

interface Bucket { label: string; pct: number; cumulative: number; people: number; inside: boolean }

/** Distribution bars with a cumulative line on top; bars past the target are red. */
export const TravelChart = memo(function TravelChart({ buckets, targetLabel }: { buckets: Bucket[]; targetLabel: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 520, H = 190, padL = 34, padB = 22, padT = 14;
  const maxPct = 100;
  const slot = (W - padL - 6) / buckets.length;
  const bw = slot * 0.6;
  const bx = (i: number) => padL + i * slot + (slot - bw) / 2;
  const by = (pct: number) => padT + (1 - pct / maxPct) * (H - padT - padB);
  const cy = (c: number) => padT + (1 - c / 100) * (H - padT - padB);
  const line = buckets.map((b, i) => `${i ? "L" : "M"}${(bx(i) + bw / 2).toFixed(1)},${cy(b.cumulative).toFixed(1)}`).join(" ");
  const hb = hover !== null ? buckets[hover] : null;
  return (
    <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="block w-full overflow-visible rounded focus-visible:outline-2 focus-visible:outline-accent" role="slider" tabIndex={0}
        aria-label={`Share of people by travel time. ${targetLabel}. Use left and right arrow keys to read each band.`}
        aria-valuetext={hb ? `${hb.label} minutes: ${hb.pct.toFixed(1)} percent of people, ${hb.cumulative.toFixed(1)} percent cumulative` : "no band selected"}
        onFocus={() => hover === null && setHover(0)} onBlur={() => setHover(null)}
        onKeyDown={(e) => {
          if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); setHover((h) => clamp((h ?? 0) + (e.key === "ArrowRight" ? 1 : -1), 0, buckets.length - 1)); }
        }}>
        <defs>
          <linearGradient id="bar-in" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#6c6a6a" /><stop offset="1" stopColor="#2a2727" /></linearGradient>
          <linearGradient id="bar-out" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#e0474f" /><stop offset="1" stopColor="#521b1a" /></linearGradient>
        </defs>
        {[0, 25, 50, 75, 100].map((t) => (
          <g key={t}>
            <line x1={padL} x2={W - 4} y1={cy(t)} y2={cy(t)} stroke="rgba(255,255,255,.07)" />
            <text x={padL - 6} y={cy(t) + 3} textAnchor="end" className="num" fontSize="9" fill="rgba(255,255,255,.4)">{t}%</text>
          </g>
        ))}
        {buckets.map((b, i) => (
          <g key={b.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} style={{ cursor: "crosshair" }}>
            <rect x={padL + i * slot} y={padT} width={slot} height={H - padT - padB} fill={hover === i ? "rgba(255,255,255,.05)" : "transparent"} />
            <motion.rect x={bx(i)} width={bw} rx="3" fill={b.inside ? "url(#bar-in)" : "url(#bar-out)"}
              initial={{ y: H - padB, height: 0 }} animate={{ y: by(b.pct), height: Math.max(1, H - padB - by(b.pct)) }}
              transition={{ type: "spring", stiffness: 100, damping: 20, delay: i * 0.04 }}
              opacity={hover === null || hover === i ? 1 : 0.55} />
            <rect x={bx(i)} y={by(b.pct)} width={bw} height="2.5" rx="1.2" fill="#e0474f" />
            <text x={bx(i) + bw / 2} y={H - 6} textAnchor="middle" className="num" fontSize="9" fill="rgba(255,255,255,.5)">{b.label}</text>
          </g>
        ))}
        <motion.path d={line} fill="none" stroke="#f3f2f1" strokeWidth="1.5" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.2, delay: 0.3 }} />
        {buckets.map((b, i) => <circle key={b.label} cx={bx(i) + bw / 2} cy={cy(b.cumulative)} r={hover === i ? 4 : 2.2} fill="#f3f2f1" />)}
      </svg>
      {hb && hover !== null && (
        <div className="pointer-events-none absolute -translate-x-1/2 rounded-xl bg-[#f3f2f1] px-3 py-1.5 text-[11px] text-ink shadow-lg"
          style={{ left: `${((bx(hover) + bw / 2) / W) * 100}%`, top: `${(cy(hb.cumulative) / H) * 100 - 26}%` }}>
          <div className="font-medium">{hb.label} min</div>
          <div className="num">{hb.pct.toFixed(1)}% of people</div>
          <div className="num opacity-60">{hb.cumulative.toFixed(1)}% cumulative</div>
        </div>
      )}
    </div>
  );
});
