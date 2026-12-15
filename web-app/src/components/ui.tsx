import { animate, motion, useMotionValue, useSpring, useTransform } from "framer-motion";
import { memo, useEffect, useId, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { WarningCircle, MapPinSimpleArea } from "@phosphor-icons/react";

const spring = { type: "spring", stiffness: 100, damping: 20 } as const;
export { spring };

/** Card whose border lights up under the cursor. Position is written to CSS vars, not React state. */
export function Spot({ className = "", children, ...rest }: { className?: string; children: ReactNode } & React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      {...rest}
      className={`spot ${className}`}
      onMouseMove={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        e.currentTarget.style.setProperty("--mx", `${e.clientX - r.left}px`);
        e.currentTarget.style.setProperty("--my", `${e.clientY - r.top}px`);
      }}
    >
      {children}
    </div>
  );
}

interface SegProps<T extends string | number> {
  value: T;
  options: { value: T; label: ReactNode; title?: string }[];
  onChange: (v: T) => void;
  tone?: "dark" | "light";
  size?: "sm" | "md";
}
/** Segmented control; the active pill glides between options via a shared layoutId. */
export function Segmented<T extends string | number>({ value, options, onChange, tone = "dark", size = "md" }: SegProps<T>) {
  const id = useId();
  const dark = tone === "dark";
  return (
    <div className={`inline-flex items-center gap-0.5 rounded-full p-1 ${dark ? "bg-white/5 ring-1 ring-white/10" : "bg-black/5 ring-1 ring-black/10"}`} role="tablist">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={String(o.value)}
            role="tab"
            data-tone={tone}
            aria-selected={active}
            title={o.title}
            onClick={() => onChange(o.value)}
            className={`press relative rounded-full ${size === "sm" ? "px-2.5 py-1 text-[11px]" : "px-3.5 py-1.5 text-xs"} font-medium ${
              active ? (dark ? "text-white" : "text-white") : dark ? "text-white/55 hover:text-white" : "text-ink/55 hover:text-ink"
            }`}
          >
            {active && (
              <motion.span layoutId={`seg-${id}`} transition={spring} className={`absolute inset-0 rounded-full ${dark ? "bg-white/14" : "bg-ink"}`} />
            )}
            <span className="relative">{o.label}</span>
          </button>
        );
      })}
    </div>
  );
}

/** Number that eases to its new value. Runs outside React render via a motion value. */
export const CountUp = memo(function CountUp({ value, decimals = 0, suffix = "", className = "" }: { value: number; decimals?: number; suffix?: string; className?: string }) {
  const mv = useMotionValue(value);
  const text = useTransform(mv, (v) => `${v.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}${suffix}`);
  const first = useRef(true);
  useEffect(() => {
    const c = animate(mv, value, { duration: first.current ? 1.1 : 0.7, ease: [0.16, 1, 0.3, 1] });
    first.current = false;
    return () => c.stop();
  }, [value, mv]);
  return <motion.span className={`num ${className}`}>{text}</motion.span>;
});

/** Button that leans toward the cursor. */
export function MagneticButton({ children, className = "", ...rest }: { children: ReactNode; className?: string } & ButtonHTMLAttributes<HTMLButtonElement>) {
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const sx = useSpring(x, { stiffness: 220, damping: 18 });
  const sy = useSpring(y, { stiffness: 220, damping: 18 });
  return (
    <motion.button
      {...(rest as object)}
      style={{ x: sx, y: sy }}
      onMouseMove={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        x.set((e.clientX - (r.left + r.width / 2)) * 0.22);
        y.set((e.clientY - (r.top + r.height / 2)) * 0.3);
      }}
      onMouseLeave={() => { x.set(0); y.set(0); }}
      whileTap={{ scale: 0.97 }}
      className={className}
    >
      {children}
    </motion.button>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`skel ${className}`} aria-hidden />;
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-2xl border border-accent/40 bg-accent/10 p-4 text-sm text-current">
      <WarningCircle size={20} weight="bold" className="mt-0.5 shrink-0 text-accent" />
      <div className="min-w-0 flex-1">
        <p className="font-medium">Could not load this view</p>
        <p className="mt-0.5 break-words opacity-70">{message}</p>
      </div>
      {onRetry && (
        <button onClick={onRetry} className="press rounded-full bg-accent px-3 py-1 text-xs font-medium text-white hover:brightness-110">Retry</button>
      )}
    </div>
  );
}

export function Empty({ title, hint }: { title: string; hint: string }) {
  return (
    <div className="flex flex-col items-center gap-2 px-6 py-10 text-center">
      <MapPinSimpleArea size={30} weight="light" className="opacity-50" />
      <p className="text-sm font-medium">{title}</p>
      <p className="max-w-xs text-xs opacity-60">{hint}</p>
    </div>
  );
}

/** Pulsing status dot. */
export const LiveDot = memo(function LiveDot({ color = "bg-ok" }: { color?: string }) {
  return (
    <span className="relative flex size-2">
      <span className={`absolute inline-flex size-full animate-ping rounded-full opacity-60 ${color}`} />
      <span className={`relative inline-flex size-2 rounded-full ${color}`} />
    </span>
  );
});

export function Delta({ value, unit = "pp" }: { value: number; unit?: string }) {
  if (Math.abs(value) < 0.05) return null;
  return <span className={`num text-[11px] font-medium ${value > 0 ? "text-ok" : "text-accent"}`}>{value > 0 ? "+" : ""}{value.toFixed(1)}{unit}</span>;
}

/** Slow drifting colour behind the frame, so the page never reads as a flat black slab. Pure CSS, transform only. */
export function Backdrop() {
  return (
    <div className="backdrop no-print" aria-hidden>
      <span className="blob blob-a" />
      <span className="blob blob-b" />
      <span className="blob blob-c" />
    </div>
  );
}

/** One signal for every page: a top bar plus a status pill, shown only if a request takes longer than a blink. */
export function LoadingIndicator({ busy }: { busy: boolean }) {
  const [show, setShow] = useState(false);
  useEffect(() => {
    if (!busy) { setShow(false); return; }
    const t = setTimeout(() => setShow(true), 180);
    return () => clearTimeout(t);
  }, [busy]);
  useEffect(() => {
    document.documentElement.toggleAttribute("data-loading", show);
    return () => document.documentElement.removeAttribute("data-loading");
  }, [show]);
  return (
    <>
      <div className={`load-bar no-print ${show ? "is-on" : ""}`} aria-hidden><span /></div>
      <div role="status" aria-live="polite" className={`load-pill no-print ${show ? "is-on" : ""}`}>
        <span className="load-dots" aria-hidden><i /><i /><i /></span>
        <span>{show ? "Updating results" : ""}</span>
      </div>
    </>
  );
}
