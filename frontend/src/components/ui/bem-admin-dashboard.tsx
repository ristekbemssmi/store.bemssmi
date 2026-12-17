"use client";

import {
  memo,
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type FormEvent,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
  type RefObject,
} from "react";
import {
  AnimatePresence,
  LazyMotion,
  MotionConfig,
  animate,
  domAnimation,
  m,
  useMotionValue,
  useMotionValueEvent,
  useReducedMotion,
  useTransform,
} from "motion/react";
import {
  ArrowRight,
  ArrowUp,
  Bell,
  Check,
  ChevronDown,
  Clock,
  CreditCard,
  Download,
  ExternalLink,
  Globe,
  Info,
  KeyRound,
  LayoutGrid,
  LogOut,
  Moon,
  MoreHorizontal,
  Package,
  Plus,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Store,
  Sun,
  Tag,
  Ticket,
  TriangleAlert,
  Truck,
  Users,
  X,
  Zap,
  type LucideIcon,
} from "lucide-react";
import {
  BACK,
  CORBEL_STYLE,
  EXPO,
  IN_OUT,
  type CorbelPalette,
  type CorbelTheme,
} from "@/components/ui/corbel-sales-dashboard";

/* =========================================================================
   Types matching Flask /admin/api/dashboard payload
   ========================================================================= */
export type BemScope = "all" | "online" | "pickup";
export type BemOrderStatus =
  | "pending_payment"
  | "paid"
  | "processing"
  | "shipped"
  | "completed"
  | "cancelled"
  | "expired";

export interface BemScopeKpi {
  active_sales: number;
  active_delta: number;
  revenue: number;
  revenue_delta: number;
  units_sold: number;
  units_delta: number;
  unit_target: number;
  paid_rate: number;
  paid_rate_delta: number;
  score: number;
  score_delta: number;
  note_title: string;
  note_body: string;
  eq_bars: number[];
}

export interface BemOrderItem {
  product_name: string;
  variant_label: string;
  sku: string;
  image_url: string;
  unit_price: number;
  quantity: number;
  subtotal: number;
}

export interface BemOrder {
  id: number;
  invoice_number: string;
  customer_name: string;
  customer_email: string;
  customer_phone: string;
  shipping_province: string;
  shipping_city: string;
  shipping_district: string;
  shipping_postal_code: string;
  shipping_address: string;
  courier_code: string;
  courier_service: string;
  shipping_cost: number;
  tracking_number: string;
  subtotal: number;
  discount_amount: number;
  voucher_code: string;
  total_amount: number;
  payment_method_pref: string;
  payment_channel: string;
  status: BemOrderStatus;
  notes: string;
  created_at: string;
  paid_at: string | null;
  shipped_at: string | null;
  completed_at: string | null;
  channel: "online" | "pickup";
  items: BemOrderItem[];
}

export interface BemProduct {
  id: number;
  sku: string;
  name: string;
  slug: string;
  category_name: string;
  price: number;
  compare_at_price: number | null;
  stock: number;
  sold_count: number;
  image_url: string;
  is_active: boolean;
  is_flash_sale: boolean;
  is_featured: boolean;
  variant_count: number;
}

export interface BemDokuTx {
  id: number;
  invoice_number: string;
  request_id: string;
  doku_uuid: string;
  mode: string;
  payment_method: string;
  status: string;
  amount: number;
  signature_verified: boolean;
  updated_at: string;
}

export interface BemVoucher {
  id: number;
  code: string;
  title: string;
  discount_type: "percent" | "fixed";
  discount_value: number;
  min_purchase: number;
  max_discount: number | null;
  usage_limit: number;
  used_count: number;
  is_active: boolean;
}

export interface BemDashboardPayload {
  store: {
    name: string;
    tagline: string;
    email: string;
    phone: string;
    address: string;
    origin_city: string;
    doku_mode: string;
    doku_client_id: string;
    doku_callback_base_url: string;
    doku_payment_due_minutes: string;
    flash_sale_title: string;
    announcement_text: string;
  };
  owner: {
    name: string;
    email: string;
  };
  counts: {
    total_orders: number;
    pending_orders: number;
    to_ship_orders: number;
    active_products: number;
    low_stock_products: number;
    customers: number;
  };
  kpi: Record<BemScope, BemScopeKpi>;
  revenue_series: {
    labels: string[];
    all: number[];
    online: number[];
    pickup: number[];
    orders_all: number[];
    orders_online: number[];
    orders_pickup: number[];
  };
  heatmap: Record<BemScope, number[][]>;
  channel_split: Record<
    BemScope,
    {
      total: number;
      delta: number;
      label: string;
      parts: { label: string; value: number }[];
    }
  >;
  orders: BemOrder[];
  products: BemProduct[];
  doku_txs: BemDokuTx[];
  vouchers: BemVoucher[];
  notices: {
    id: string;
    kind: "order" | "stock" | "doku";
    text: string;
    meta: string;
  }[];
}

/* =========================================================================
   Formatters & constants
   ========================================================================= */
const rp = (n: number) => `Rp ${Math.round(n || 0).toLocaleString("id-ID")}`;
const rpShort = (n: number) => {
  const abs = Math.abs(n || 0);
  if (abs >= 1_000_000) return `Rp ${(n / 1_000_000).toFixed(1)}jt`;
  if (abs >= 1_000) return `Rp ${Math.round(n / 1_000)}rb`;
  return `Rp ${Math.round(n)}`;
};
const num = (n: number) => Math.round(n || 0).toLocaleString("id-ID");
const pct = (n: number, d = 0) => `${(n * 100).toFixed(d)}%`;
const initialsOf = (name: string) =>
  name
    .replace(/&/g, "")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w.charAt(0).toUpperCase())
    .join("") || "BM";

const hueOf = (seed: string) => {
  let h = 0;
  for (let i = 0; i < seed.length; i++) h = (h * 31 + seed.charCodeAt(i)) % 360;
  return h;
};

const fillY = (v: number, max: number) => (1 - Math.min(1, max > 0 ? v / max : 0)) * 100;

const SCOPES: { id: BemScope; label: string }[] = [
  { id: "all", label: "Semua Kanal" },
  { id: "online", label: "Kurir Online" },
  { id: "pickup", label: "Ambil Sekretariat" },
];

const FLOW: BemOrderStatus[] = [
  "pending_payment",
  "paid",
  "processing",
  "shipped",
  "completed",
];

const STATUS_LABEL: Record<BemOrderStatus, string> = {
  pending_payment: "Menunggu Bayar",
  paid: "Sudah Dibayar",
  processing: "Dikemas",
  shipped: "Dikirim",
  completed: "Selesai",
  cancelled: "Dibatalkan",
  expired: "Kedaluwarsa",
};

const STATUS_DOT: Record<BemOrderStatus, string> = {
  pending_payment: "var(--cb-warn)",
  paid: "var(--cb-primary)",
  processing: "var(--cb-sea)",
  shipped: "var(--cb-primary)",
  completed: "var(--cb-up)",
  cancelled: "var(--cb-down)",
  expired: "var(--cb-faint)",
};

const DAYS = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"];
const DAYPARTS = ["00:00 – 08:00", "08:00 – 12:00", "12:00 – 16:00", "16:00 – 24:00"];
const DAYPART_SHORT = ["00–08", "08–12", "12–16", "16–24"];

const PALETTE_OPTS: { id: CorbelPalette; label: string; sw: string[] }[] = [
  { id: "bemssmi", label: "BEM SSMI (Navy & Emas)", sw: ["#1E2E50", "#324879", "#F4E06D", "#F1F5FF"] },
  { id: "ocean", label: "Ocean", sw: ["#173f5f", "#9fcbef", "#9fdce0", "#8fc6d6"] },
  { id: "sage", label: "Sage", sw: ["#234a3a", "#bfe0c4", "#ece2a8", "#e9c9a7"] },
  { id: "pastel", label: "Pastel", sw: ["#a9d2f1", "#a7e1ca", "#f1e08f", "#f6b4a3"] },
  { id: "mono", label: "Putih Minimalis", sw: ["#111111", "#ffffff", "#fafafa", "#e4e4e7"] },
];

type BemView = "dashboard" | "orders" | "products" | "doku" | "settings";

const PAGES: Record<BemView, { id: BemView; label: string; icon: LucideIcon }> = {
  dashboard: { id: "dashboard", label: "Ringkasan", icon: LayoutGrid },
  orders: { id: "orders", label: "Pesanan", icon: ShoppingCart },
  products: { id: "products", label: "Produk", icon: Package },
  doku: { id: "doku", label: "DOKU & Webhook", icon: CreditCard },
  settings: { id: "settings", label: "Pengaturan", icon: Settings },
};

const TABS: BemView[] = ["dashboard", "orders", "products", "doku", "settings"];

function getCsrfToken(): string {
  return (
    document.querySelector<HTMLMetaElement>('meta[name="csrf-token"]')?.content || ""
  );
}

/* =========================================================================
   Shared primitive components (LazyMotion `m.*`)
   ========================================================================= */
function BrandMark({ className = "" }: { className?: string }) {
  return <ShoppingBag className={className} strokeWidth={2.2} aria-hidden="true" />;
}

function Avatar({ name, size = 36 }: { name: string; size?: number }) {
  const hue = hueOf(name);
  return (
    <span
      className="cb-av"
      style={
        {
          ["--h" as string]: String(hue),
          width: size,
          height: size,
          fontSize: size <= 28 ? 11 : 12,
        } as CSSProperties
      }
      aria-hidden="true"
    >
      {initialsOf(name)}
    </span>
  );
}

function Count({
  value,
  format,
  duration = 1.0,
  delay = 0,
  className,
}: {
  value: number;
  format: (n: number) => string;
  duration?: number;
  delay?: number;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const mv = useMotionValue(0);
  const text = useTransform(mv, (v) => format(v));
  useEffect(() => {
    if (reduce) {
      mv.set(value);
      return;
    }
    const c = animate(mv, value, { duration, delay, ease: [0.33, 1, 0.68, 1] });
    return () => c.stop();
  }, [value, duration, delay, reduce, mv]);
  return <m.span className={className}>{text}</m.span>;
}

function Delta({ v, points = false }: { v: number; points?: boolean }) {
  const down = v < 0;
  const txt = points ? `${Math.abs(v * 100).toFixed(1)} pt` : `${Math.abs(v * 100).toFixed(1)}%`;
  return (
    <span className={`cb-delta ${down ? "is-down" : ""}`}>
      <ArrowUp size={12} strokeWidth={2.4} aria-hidden="true" />
      <span className="sr-only">{down ? "turun " : "naik "}</span>
      {txt}
    </span>
  );
}

function InfoDot({ text }: { text: string }) {
  return (
    <span
      className="cb-faint inline-grid place-items-center rounded-full"
      tabIndex={0}
      role="note"
      aria-label={text}
      title={text}
    >
      <Info size={14} aria-hidden="true" />
    </span>
  );
}

function Segmented<T extends string>({
  items,
  value,
  onChange,
  label,
  small = false,
  tabs = false,
  counts,
}: {
  items: { id: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
  label: string;
  small?: boolean;
  tabs?: boolean;
  counts?: Partial<Record<T, number>>;
}) {
  const i = Math.max(
    0,
    items.findIndex((x) => x.id === value),
  );
  const onKey = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const n = (i + (e.key === "ArrowRight" ? 1 : items.length - 1)) % items.length;
    const next = items[n];
    if (!next) return;
    onChange(next.id);
    const btn = e.currentTarget.querySelectorAll("button")[n];
    btn?.focus();
  };
  return (
    <div
      role={tabs ? "tablist" : "group"}
      aria-label={label}
      onKeyDown={onKey}
      className="cb-well relative inline-grid auto-cols-fr grid-flow-col rounded-full p-[3px]"
    >
      <span
        className="pointer-events-none absolute inset-y-[3px] left-[3px]"
        style={{ width: `calc((100% - 6px) / ${items.length})` }}
        aria-hidden="true"
      >
        <m.span
          className="block h-full rounded-full bg-[var(--cb-glass-3)] shadow-[0_2px_8px_rgba(20,40,56,.1)] [.cb[data-theme=dark]_&]:bg-white/15"
          initial={false}
          animate={{ x: `${i * 100}%` }}
          transition={{ duration: 0.45, ease: EXPO }}
        />
      </span>
      {items.map((it) => {
        const on = it.id === value;
        const n = counts?.[it.id];
        return (
          <button
            key={it.id}
            type="button"
            role={tabs ? "tab" : undefined}
            aria-selected={tabs ? on : undefined}
            aria-pressed={tabs ? undefined : on}
            tabIndex={tabs && !on ? -1 : 0}
            onClick={() => onChange(it.id)}
            className={`relative z-[1] inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-full font-semibold transition-colors ${small ? "h-7 px-[11px] text-xs" : "h-8 px-3.5 text-[12.5px]"} ${on ? "" : "cb-muted hover:text-[var(--cb-text)]"}`}
          >
            {it.label}
            {n !== undefined && (
              <span
                className={`min-w-5 rounded-full px-1.5 text-center text-[11px] font-semibold leading-[18px] transition-colors ${on ? "bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)]" : "cb-well cb-faint"}`}
              >
                {n}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

interface PillItem<T extends string> {
  id: T;
  label: string;
  count?: number;
}

function PillTabs<T extends string>({
  items,
  value,
  onSelect,
  label,
}: {
  items: PillItem<T>[];
  value: T;
  onSelect: (v: T) => void;
  label: string;
}) {
  const track = useRef<HTMLDivElement>(null);
  const l = useMotionValue(0);
  const r = useMotionValue(0);
  const t = useMotionValue(0);
  const b = useMotionValue(0);
  const op = useMotionValue(0);
  const clip = useTransform(
    [l, r, t, b],
    ([a, c, d, e]) => `inset(${d}px ${c}px ${e}px ${a}px round 999px)`,
  );
  const prev = useRef<[number, number] | null>(null);
  const reduce = useReducedMotion();

  const place = useCallback(
    (animated: boolean) => {
      const box = track.current;
      if (!box) return;
      const el = box.querySelector<HTMLElement>(`[data-tab="${value}"]`);
      if (!el || !el.offsetWidth) {
        animate(op, 0, { duration: 0.2 });
        prev.current = null;
        return;
      }
      const W = box.scrollWidth;
      const H = box.offsetHeight;
      const L0 = el.offsetLeft;
      const R0 = W - (el.offsetLeft + el.offsetWidth);
      t.set(el.offsetTop);
      b.set(H - (el.offsetTop + el.offsetHeight));
      const p = prev.current;
      prev.current = [L0, R0];
      if (!animated || reduce || !p) {
        l.set(L0);
        r.set(R0);
        animate(op, 1, { duration: p || !animated ? 0 : 0.2 });
        return;
      }
      animate(op, 1, { duration: 0.2 });
      const right = L0 > p[0];
      animate(l, L0, { duration: right ? 0.52 : 0.34, ease: right ? IN_OUT : BACK });
      animate(r, R0, { duration: right ? 0.34 : 0.52, ease: right ? BACK : IN_OUT });
    },
    [value, reduce, l, r, t, b, op],
  );

  useLayoutEffect(() => {
    place(true);
  }, [place]);

  useEffect(() => {
    const box = track.current;
    if (!box) return;
    const ro = new ResizeObserver(() => place(false));
    ro.observe(box);
    return () => ro.disconnect();
  }, [place]);

  const labelRow = (copy: boolean) =>
    items.map((it) => {
      const on = it.id === value;
      const inner = (
        <>
          {it.label}
          {it.count !== undefined && it.count > 0 ? (
            <span
              className={`min-w-5 rounded-full px-1.5 text-center text-[11px] font-bold leading-4 ${copy ? "bg-white/20 [.cb[data-theme=dark]_&]:bg-black/15" : "cb-well"}`}
            >
              {it.count}
            </span>
          ) : null}
        </>
      );
      const cls =
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full font-semibold px-4 py-2.5 text-[13.5px]";
      return copy ? (
        <span key={it.id} className={cls}>
          {inner}
        </span>
      ) : (
        <button
          key={it.id}
          type="button"
          data-tab={it.id}
          aria-current={on ? "page" : undefined}
          onClick={() => onSelect(it.id)}
          className={`${cls} relative z-[1] transition-colors ${on ? "" : "hover:bg-[var(--cb-well)]"}`}
        >
          {inner}
        </button>
      );
    });

  return (
    <nav
      aria-label={label}
      className="cb-noscroll min-w-0 max-w-full overflow-x-auto rounded-full bg-[var(--cb-glass)] shadow-[inset_0_0_0_1px_var(--cb-rim)]"
    >
      <div ref={track} className="relative flex w-max gap-0.5 p-1">
        {labelRow(false)}
        <m.span
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-[2] flex gap-0.5 p-1 bg-[var(--cb-pill)] text-[var(--cb-on-pill)]"
          style={{ clipPath: clip, opacity: op }}
        >
          {labelRow(true)}
        </m.span>
      </div>
    </nav>
  );
}

const RiseTitle = memo(function RiseTitle({ text }: { text: string }) {
  const words = text.split(" ");
  let n = 0;
  return (
    <h1
      aria-label={text}
      className="cb-canvas-title whitespace-nowrap text-[26px] font-semibold leading-[1.06] tracking-[-0.025em] lg:text-[clamp(26px,2.2vw,34px)]"
    >
      {words.map((w, wi) => (
        <span key={`${text}-${wi}`} aria-hidden="true">
          <span className="inline-block overflow-hidden pb-[.08em] align-top -mb-[.08em]">
            {[...w].map((c, ci) => {
              const d = n++ * 0.016;
              return (
                <m.span
                  key={ci}
                  className="inline-block"
                  initial={{ y: "105%" }}
                  animate={{ y: 0 }}
                  transition={{ duration: 0.65, ease: EXPO, delay: d }}
                >
                  {c}
                </m.span>
              );
            })}
          </span>
          {wi < words.length - 1 ? " " : null}
        </span>
      ))}
    </h1>
  );
});

function Land({
  i = 0,
  className = "",
  children,
  label,
}: {
  i?: number;
  className?: string;
  children: ReactNode;
  label?: string;
}) {
  return (
    <m.section
      aria-label={label}
      className={className}
      initial={{ opacity: 0, y: 20, scale: 0.99 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.72, ease: EXPO, delay: 0.04 + i * 0.06 }}
    >
      {children}
    </m.section>
  );
}

function useSize<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => {
      if (e) setSize({ w: e.contentRect.width, h: e.contentRect.height });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, size] as const;
}

/* =========================================================================
   KPI Tiles & Mini Charts
   ========================================================================= */
function KpiTile({
  i,
  tone,
  label,
  tip,
  value,
  format,
  delta,
  points,
  more,
  onMore,
  children,
}: {
  i: number;
  tone: "sky" | "mint" | "lemon" | "coral";
  label: string;
  tip: string;
  value: number;
  format: (n: number) => string;
  delta: number;
  points?: boolean;
  more: string;
  onMore: () => void;
  children: ReactNode;
}) {
  return (
    <m.article
      className={`cb-tile cb-${tone} grid min-w-0 gap-3 px-5 pb-4 pt-[18px] max-sm:gap-2 max-sm:p-3.5`}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.55, ease: BACK, delay: 0.16 + i * 0.06 }}
      whileHover={{ y: -3, transition: { duration: 0.35, ease: BACK } }}
    >
      <h2 className="cb-muted flex items-center gap-1.5 text-[12.5px] font-semibold">
        {label} <InfoDot text={tip} />
      </h2>
      <div className="flex items-end justify-between gap-3">
        <div className="grid min-w-0 gap-2">
          <p className="whitespace-nowrap text-[24px] font-semibold leading-[1.1] tracking-[-0.025em] max-sm:text-[19px]">
            <Count value={value} format={format} duration={1.0} delay={0.28} />
          </p>
          <p className="cb-faint flex flex-wrap items-center gap-1.5 text-[12px]">
            <Delta v={delta} points={points} />
            <span className="max-sm:hidden">performa periode ini</span>
          </p>
        </div>
        <div className="flex h-11 w-[76px] flex-none items-end justify-end max-sm:hidden" aria-hidden="true">
          {children}
        </div>
      </div>
      <button
        type="button"
        onClick={onMore}
        className="cb-muted inline-flex w-full items-center gap-1.5 border-t border-dashed border-[var(--cb-line-2)] pt-2.5 text-left text-[12.5px] font-semibold underline decoration-[var(--cb-line-2)] underline-offset-[3px] hover:decoration-current max-sm:text-xs"
      >
        {more}
      </button>
    </m.article>
  );
}

function MiniBars({ values, delay }: { values: number[]; delay: number }) {
  const safe = values.length ? values : [1, 1, 1];
  const max = Math.max(...safe, 1);
  return (
    <span className="flex h-[42px] items-stretch gap-[5px]">
      {safe.map((v, i) => (
        <span key={i} className="cb-well relative w-[12px] overflow-hidden rounded-[5px]">
          <m.span
            className="absolute inset-0 rounded-[5px]"
            style={{
              background: i === safe.length - 1 ? "var(--cb-primary)" : "var(--cb-c2)",
            }}
            initial={{ y: "100%" }}
            animate={{ y: `${fillY(Math.max(v, max * 0.12), max)}%` }}
            transition={{ duration: 0.85, ease: EXPO, delay: delay + i * 0.06 }}
          />
        </span>
      ))}
    </span>
  );
}

function Spark({ pts, delay }: { pts: number[]; delay: number }) {
  const id = useId().replace(/:/g, "");
  const series = pts.length >= 2 ? pts : [0, ...pts, 1];
  const lo = Math.min(...series);
  const hi = Math.max(...series, lo + 1);
  const xy = series.map(
    (v, i) =>
      [4 + (i * 72) / Math.max(1, series.length - 1), 34 - ((v - lo) / (hi - lo)) * 26] as const,
  );
  const line = xy.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
  const end = xy[xy.length - 1] ?? [76, 20];
  return (
    <svg viewBox="0 0 80 40" className="h-10 w-[80px] overflow-visible">
      <defs>
        <linearGradient id={`${id}g`} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" style={{ stopColor: "var(--cb-c1)", stopOpacity: 0.28 }} />
          <stop offset="1" style={{ stopColor: "var(--cb-c1)", stopOpacity: 0 }} />
        </linearGradient>
      </defs>
      <m.path
        d={`${line} L76 40 L4 40 Z`}
        fill={`url(#${id}g)`}
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.7, delay: delay + 0.4 }}
      />
      <m.path
        d={line}
        fill="none"
        stroke="var(--cb-c1)"
        strokeWidth={2.2}
        strokeLinecap="round"
        strokeLinejoin="round"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 1.0, ease: IN_OUT, delay }}
      />
      <m.circle
        cx={end[0]}
        cy={end[1]}
        r={3.2}
        fill="var(--cb-surface)"
        stroke="var(--cb-c1)"
        strokeWidth={2.2}
        initial={{ scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ duration: 0.45, ease: BACK, delay: delay + 0.9 }}
      />
    </svg>
  );
}

function MiniRing({ share, delay }: { share: number; delay: number }) {
  const clamped = Math.max(0.05, Math.min(1, share));
  return (
    <span className="relative h-[46px] w-[46px]">
      <svg viewBox="0 0 44 44" className="h-full w-full -rotate-90">
        <circle cx="22" cy="22" r="17" fill="none" strokeWidth={5} stroke="var(--cb-well)" />
        <m.circle
          cx="22"
          cy="22"
          r="17"
          fill="none"
          strokeWidth={5}
          stroke="var(--cb-c3)"
          strokeLinecap="round"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: clamped }}
          transition={{ duration: 1.1, ease: IN_OUT, delay }}
        />
      </svg>
      <b className="absolute inset-0 grid place-items-center text-[11px] font-semibold">
        <Count value={clamped * 100} format={(n) => `${Math.round(n)}%`} duration={1.1} delay={delay} />
      </b>
    </span>
  );
}

function Equaliser({ values, delay }: { values: number[]; delay: number }) {
  return (
    <span className="flex h-[42px] items-stretch gap-[3px]">
      {values.map((v, i) => (
        <span key={i} className="cb-well relative w-[5px] overflow-hidden rounded-[3px]">
          <m.span
            className="absolute inset-0 rounded-[3px]"
            style={{ background: i === values.length - 1 ? "var(--cb-primary)" : "var(--cb-c2)" }}
            initial={{ y: "100%" }}
            animate={{ y: `${fillY(v, 1)}%` }}
            transition={{ duration: 0.75, ease: EXPO, delay: delay + i * 0.03 }}
          />
        </span>
      ))}
    </span>
  );
}

/* =========================================================================
   Gauge, Revenue Chart (travelling lens), Heatmap, Donut
   ========================================================================= */
const TICKS = 31;
const GAUGE_ARC = "M30 125 A90 90 0 0 1 210 125";
const TICK_LINES = Array.from({ length: TICKS }, (_, i) => {
  const a = Math.PI - (i / (TICKS - 1)) * Math.PI;
  const r1 = 104;
  const r2 = i % 5 === 0 ? 113 : 109;
  return {
    x1: 120 + r1 * Math.cos(a),
    y1: 125 - r1 * Math.sin(a),
    x2: 120 + r2 * Math.cos(a),
    y2: 125 - r2 * Math.sin(a),
  };
});

const Gauge = memo(function Gauge({ score, scoreD }: { score: number; scoreD: number }) {
  const id = useId().replace(/:/g, "");
  const reduce = useReducedMotion();
  const v = useMotionValue(0);
  const first = useRef(true);
  useEffect(() => {
    if (reduce) {
      v.set(score);
      return;
    }
    const c = animate(v, score, { duration: 1.4, delay: first.current ? 0.3 : 0, ease: IN_OUT });
    first.current = false;
    return () => c.stop();
  }, [score, reduce, v]);
  const len = useTransform(v, (x) => x / 100);
  const kx = useTransform(v, (x) => 120 + 90 * Math.cos(Math.PI - (x / 100) * Math.PI));
  const ky = useTransform(v, (x) => 125 - 90 * Math.sin(Math.PI - (x / 100) * Math.PI));
  const txt = useTransform(v, (x) => String(Math.round(x)));
  const [lit, setLit] = useState(-1);
  useMotionValueEvent(v, "change", (x) => {
    const n = x > 0.5 ? Math.round((x / 100) * (TICKS - 1)) : -1;
    setLit((p) => (p === n ? p : n));
  });
  return (
    <div className="relative mx-auto mt-0.5 w-full max-w-[290px]">
      <svg
        viewBox="0 0 240 136"
        className="block h-auto w-full overflow-visible"
        role="img"
        aria-label={`Skor performa toko ${score} dari 100`}
      >
        <defs>
          <linearGradient id={`${id}g`} x1="0" x2="1" y1="0" y2="0">
            <stop offset="0" style={{ stopColor: "var(--cb-c2)" }} />
            <stop offset=".55" style={{ stopColor: "var(--cb-c1)" }} />
            <stop offset="1" style={{ stopColor: "var(--cb-c4)" }} />
          </linearGradient>
        </defs>
        <g>
          {TICK_LINES.map((t, i) => (
            <line
              key={i}
              x1={t.x1}
              y1={t.y1}
              x2={t.x2}
              y2={t.y2}
              stroke="var(--cb-primary)"
              strokeWidth={2}
              strokeLinecap="round"
              style={{ opacity: i <= lit ? 0.85 : 0.14, transition: "opacity .25s" }}
            />
          ))}
        </g>
        <path d={GAUGE_ARC} fill="none" stroke="var(--cb-well)" strokeWidth={16} strokeLinecap="round" />
        <m.path
          d={GAUGE_ARC}
          fill="none"
          stroke={`url(#${id}g)`}
          strokeWidth={16}
          strokeLinecap="round"
          style={{ pathLength: len }}
        />
        <m.circle r={10} cx={kx} cy={ky} fill="var(--cb-surface)" stroke="var(--cb-primary)" strokeWidth={3} />
        <m.circle r={4} cx={kx} cy={ky} fill="var(--cb-primary)" />
      </svg>
      <div className="absolute inset-x-0 bottom-0 grid justify-items-center gap-0.5">
        <p className="flex items-center gap-1.5">
          <m.b className="text-[34px] font-semibold leading-none tracking-[-0.035em]">{txt}</m.b>
          <span className={`cb-delta ${scoreD < 0 ? "is-down" : ""}`}>
            <ArrowUp size={12} strokeWidth={2.4} aria-hidden="true" />
            {scoreD >= 0 ? "+" : "−"}
            {Math.abs(scoreD)}
          </span>
        </p>
        <small className="cb-faint text-xs">dari 100 poin</small>
      </div>
    </div>
  );
});

const RevenueChart = memo(function RevenueChart({
  labels,
  values,
  orderCounts,
}: {
  labels: string[];
  values: number[];
  orderCounts: number[];
}) {
  const nBars = Math.max(1, labels.length);
  const [pinned, setPinned] = useState(nBars - 1);
  const [shown, setShown] = useState(nBars - 1);
  const [capKey, setCapKey] = useState(0);
  const [entered, setEntered] = useState(false);
  const [plotRef, plot] = useSize<HTMLDivElement>();
  const colsRef = useRef<HTMLDivElement>(null);
  const btns = useRef<(HTMLButtonElement | null)[]>([]);
  const reduce = useReducedMotion();

  useEffect(() => {
    setPinned(nBars - 1);
    setShown(nBars - 1);
  }, [nBars]);

  useEffect(() => {
    const t = window.setTimeout(() => setEntered(true), reduce ? 0 : 1200);
    return () => window.clearTimeout(t);
  }, [reduce]);

  const rawMax = Math.max(...values, 100000);
  const magnitude = Math.pow(10, Math.floor(Math.log10(rawMax)));
  const max = Math.ceil((rawMax * 1.12) / magnitude) * magnitude;
  const total = values.reduce((a, b) => a + b, 0);
  const avg = total / nBars;
  const safeShown = Math.min(shown, nBars - 1);
  const v = values[safeShown] ?? 0;
  const ord = orderCounts[safeShown] ?? 0;
  const H = plot.h || 238;
  const barTop = (H * fillY(v, max)) / 100;
  const tipY = Math.max(-10, barTop - 94);

  const nearest = (x: number) => {
    const box = colsRef.current?.getBoundingClientRect();
    if (!box || !box.width) return safeShown;
    return Math.max(0, Math.min(nBars - 1, Math.floor(((x - box.left) / box.width) * nBars)));
  };

  const onKey = (i: number) => (e: ReactKeyboardEvent<HTMLButtonElement>) => {
    const n =
      e.key === "ArrowRight"
        ? i + 1
        : e.key === "ArrowLeft"
          ? i - 1
          : e.key === "Home"
            ? 0
            : e.key === "End"
              ? nBars - 1
              : -1;
    if (n < 0 || n >= nBars) return;
    e.preventDefault();
    setPinned(n);
    setShown(n);
    btns.current[n]?.focus();
  };

  const glide = entered ? { duration: 0.45, ease: EXPO } : { duration: 0.65, ease: EXPO, delay: 1.0 };

  return (
    <>
      <header className="mb-3.5 flex min-h-8 flex-wrap items-center gap-x-2.5 gap-y-1">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          Omzet Harian (7 Hari Terakhir)
          <InfoDot text="Data real-time dari pesanan lunas, diproses, dikirim, dan selesai di SQLite." />
        </h2>
        <span className="cb-faint ml-auto text-[12.5px] font-semibold">
          Total: {rp(total)}
        </span>
      </header>
      <div className="relative pb-7">
        <div ref={plotRef} className="relative h-[238px] max-sm:h-[210px]">
          <div className="absolute inset-0 flex flex-col justify-between" aria-hidden="true">
            {Array.from({ length: 5 }, (_, i) => (
              <div key={i} className="relative h-0 pl-16 max-sm:pl-12">
                <m.i
                  className="block origin-left border-t border-dashed border-[var(--cb-line-2)]"
                  initial={{ scaleX: 0 }}
                  animate={{ scaleX: 1 }}
                  transition={{ duration: 0.9, ease: EXPO, delay: 0.35 + i * 0.05 }}
                />
                <span className="cb-faint absolute left-0 -top-2 w-14 text-right text-[11px] max-sm:w-11">
                  {i === 4 ? "Rp 0" : rpShort(max * (1 - i / 4))}
                </span>
              </div>
            ))}
          </div>

          <m.div
            className="pointer-events-none absolute left-16 right-0 top-0 z-[2] h-0 border-t-[1.5px] border-dashed border-[var(--cb-c4)] max-sm:left-12"
            initial={{ opacity: 0, y: H }}
            animate={{ opacity: 1, y: H * (1 - avg / max) }}
            transition={{ duration: 0.85, ease: EXPO, delay: entered ? 0.1 : 0.95 }}
            aria-hidden="true"
          >
            <span className="absolute -top-[21px] right-0 rounded-md bg-[var(--cb-sea-soft)] px-[7px] py-px text-[11px] font-semibold text-[var(--cb-sea)]">
              rata-rata {rpShort(avg)}
            </span>
          </m.div>

          <div
            ref={colsRef}
            role="group"
            aria-label="Omzet harian 7 hari terakhir. Gunakan panah kiri/kanan untuk membaca setiap hari."
            className="absolute inset-y-0 left-16 right-0 grid max-sm:left-12"
            style={{ gridTemplateColumns: `repeat(${nBars}, minmax(0, 1fr))` }}
            onPointerMove={(e) => {
              if (e.pointerType === "mouse") {
                const i = nearest(e.clientX);
                if (i !== shown) setShown(i);
              }
            }}
            onPointerLeave={(e) => {
              if (e.pointerType === "mouse") setShown(pinned);
            }}
            onClick={(e) => {
              const i = nearest(e.clientX);
              setPinned(i);
              setShown(i);
              setCapKey((k) => k + 1);
            }}
          >
            <m.div
              className="pointer-events-none absolute inset-y-0 left-0 z-[1] flex justify-center"
              style={{ width: `${100 / nBars}%` }}
              initial={{ x: "0%", opacity: 0 }}
              animate={{ x: `${safeShown * 100}%`, opacity: 1 }}
              transition={{ x: glide, opacity: { duration: 0.25, delay: entered ? 0 : 0.95 } }}
              aria-hidden="true"
            >
              <span className="relative h-full w-[min(36px,66%)] overflow-hidden rounded-full">
                <m.span
                  className="cb-lens absolute inset-0 rounded-full"
                  initial={{ y: "100%" }}
                  animate={{ y: `${fillY(v, max)}%` }}
                  transition={
                    entered ? { duration: 0.5, ease: EXPO } : { duration: 0.7, ease: EXPO, delay: 0.9 }
                  }
                >
                  <m.span
                    key={capKey}
                    className="absolute left-1/2 top-[7px] -ml-[5px] h-2.5 w-2.5 rounded-full bg-white shadow-[0_0_0_4px_rgba(255,255,255,.3)]"
                    initial={{ scale: capKey ? 1.8 : 1 }}
                    animate={{ scale: 1 }}
                    transition={{ duration: 0.5, ease: BACK }}
                  />
                </m.span>
              </span>
            </m.div>

            {labels.map((lbl, i) => (
              <button
                key={lbl}
                ref={(el) => {
                  btns.current[i] = el;
                }}
                type="button"
                tabIndex={i === pinned ? 0 : -1}
                aria-label={`${lbl}: ${rp(values[i] ?? 0)}, ${orderCounts[i] ?? 0} pesanan`}
                onFocus={() => setShown(i)}
                onBlur={() => setShown(pinned)}
                onKeyDown={onKey(i)}
                className="group relative flex h-full justify-center rounded-[10px] focus-visible:outline-offset-[-2px]"
              >
                <span className="relative h-full w-[min(36px,66%)] overflow-hidden rounded-full">
                  <m.span
                    className="cb-hatch absolute inset-0 rounded-full"
                    initial={{ y: "100%" }}
                    animate={{ y: `${fillY(values[i] ?? 0, max)}%` }}
                    transition={{
                      duration: entered ? 0.65 : 0.9,
                      ease: EXPO,
                      delay: (entered ? 0.04 : 0.35) + i * 0.04,
                    }}
                  />
                </span>
                <m.span
                  className={`absolute -bottom-[25px] text-[11px] transition-colors ${i === safeShown ? "font-semibold" : "cb-faint"}`}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.45, delay: 0.35 + i * 0.03 }}
                >
                  {lbl}
                </m.span>
              </button>
            ))}

            <m.div
              className="pointer-events-none absolute left-0 top-0 z-[3]"
              style={{ width: `${100 / nBars}%` }}
              initial={{ x: "0%", y: tipY, opacity: 0, scale: 0.92 }}
              animate={{ x: `${safeShown * 100}%`, y: tipY, opacity: 1, scale: 1 }}
              transition={{
                x: glide,
                y: glide,
                opacity: { duration: 0.35, delay: entered ? 0 : 1.15 },
                scale: { duration: 0.45, ease: BACK, delay: entered ? 0 : 1.15 },
              }}
              aria-hidden="true"
            >
              <m.div
                className="cb-tip absolute left-1/2 top-0 min-w-[192px] rounded-xl px-3 py-2.5 text-xs"
                initial={false}
                animate={{ x: `-${10 + (safeShown / Math.max(1, nBars - 1)) * 80}%` }}
                transition={glide}
              >
                <p className="mb-[6px] flex items-center justify-between gap-2 font-semibold">
                  <span>{labels[safeShown]}</span>
                  <span className="rounded-[5px] bg-[rgba(142,195,234,.22)] px-1.5 py-px text-[10.5px]">
                    SQLite
                  </span>
                </p>
                <dl className="m-0 grid gap-1">
                  <div className="flex justify-between gap-4">
                    <dt className="opacity-70">Omzet</dt>
                    <dd className="m-0 whitespace-nowrap font-semibold">{rp(v)}</dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="opacity-70">Pesanan</dt>
                    <dd className="m-0 whitespace-nowrap font-semibold">{num(ord)} order</dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="opacity-70">Rata-rata</dt>
                    <dd className="m-0 whitespace-nowrap font-semibold">
                      {ord > 0 ? rp(v / ord) : "Rp 0"}
                    </dd>
                  </div>
                </dl>
              </m.div>
            </m.div>
          </div>
        </div>
      </div>
    </>
  );
});

const Heatmap = memo(function Heatmap({ grid }: { grid: number[][] }) {
  const max = Math.max(...grid.flat(), 1);
  const level = (v: number) => (v <= 0 ? 0 : Math.max(1, Math.ceil((v / max) * 4)));
  const [hot, setHot] = useState<{ r: number; c: number; x: number; y: number } | null>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const first = useRef(true);
  useEffect(() => {
    first.current = false;
  }, []);

  const show = (r: number, c: number, el: HTMLElement) => {
    const card = cardRef.current?.getBoundingClientRect();
    const rc = el.getBoundingClientRect();
    if (!card) return;
    setHot({ r, c, x: rc.left - card.left + rc.width / 2, y: rc.top - card.top });
  };

  return (
    <div ref={cardRef} className="relative">
      <header className="mb-3.5 flex min-h-8 items-center gap-2.5">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          Distribusi Waktu Order
          <InfoDot text="Pola jam dan hari transaksi mahasiswa di BEM SSMI Store." />
        </h2>
        <div className="cb-faint ml-auto flex items-center gap-1 text-[11px]" aria-hidden="true">
          <span className="mx-[3px]">0</span>
          {[0, 1, 2, 3, 4].map((l) => (
            <i
              key={l}
              className={`h-3.5 w-3.5 rounded ${l >= 3 ? "max-sm:hidden" : ""}`}
              style={{ background: `var(--cb-heat-${l})` }}
            />
          ))}
          <span className="mx-[3px]">{num(max)}</span>
        </div>
      </header>
      <div
        className="grid grid-cols-[96px_repeat(7,minmax(0,1fr))] items-center gap-[7px] max-md:grid-cols-[50px_repeat(7,minmax(0,1fr))] max-md:gap-[5px]"
        onPointerLeave={() => setHot(null)}
      >
        <span />
        {DAYS.map((d) => (
          <span key={d} className="cb-faint text-center text-[11px]">
            {d}
          </span>
        ))}
        {grid.map((row, r) => (
          <div key={r} className="contents">
            <span className="cb-faint whitespace-nowrap text-[11px]">
              <span className="max-md:hidden">{DAYPARTS[r]}</span>
              <span className="md:hidden">{DAYPART_SHORT[r]}</span>
            </span>
            {row.map((v, c) => (
              <span
                key={c}
                className="h-8 max-md:h-[26px]"
                onPointerEnter={(e) => show(r, c, e.currentTarget)}
              >
                <m.i
                  className="block h-full rounded-[10px] max-md:rounded-[7px]"
                  style={{
                    background: `var(--cb-heat-${level(v)})`,
                    boxShadow:
                      hot && hot.r === r && hot.c === c
                        ? "0 0 0 2px var(--cb-surface), 0 0 0 3.5px var(--cb-primary)"
                        : undefined,
                    transition: "background-color .35s, box-shadow .2s",
                  }}
                  initial={first.current ? { scale: 0.4, opacity: 0 } : false}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ duration: 0.5, ease: BACK, delay: 0.25 + (r * 7 + c) * 0.015 }}
                />
              </span>
            ))}
          </div>
        ))}
      </div>
      <AnimatePresence>
        {hot && (
          <m.div
            className="cb-tip pointer-events-none absolute left-0 top-0 z-[3] grid gap-px whitespace-nowrap rounded-[10px] px-[11px] py-[7px] text-xs"
            initial={{ opacity: 0, scale: 0.94, x: hot.x, y: hot.y - 52 }}
            animate={{ opacity: 1, scale: 1, x: hot.x, y: hot.y - 52 }}
            exit={{ opacity: 0, scale: 0.94 }}
            transition={{
              x: { duration: 0.25, ease: BACK },
              y: { duration: 0.25, ease: BACK },
              default: { duration: 0.2, ease: BACK },
            }}
            style={{ translateX: "-50%" }}
            aria-hidden="true"
          >
            <b className="font-semibold">{num(grid[hot.r]?.[hot.c] ?? 0)} aktivitas</b>
            <span className="opacity-70">
              {DAYS[hot.c]}, {DAYPARTS[hot.r]}
            </span>
          </m.div>
        )}
      </AnimatePresence>
    </div>
  );
});

const GAP = 1.4;
const Donut = memo(function Donut({
  data,
}: {
  data: { total: number; delta: number; label: string; parts: { label: string; value: number }[] };
}) {
  const [focus, setFocus] = useState(-1);
  const first = useRef(true);
  useEffect(() => {
    first.current = false;
  }, []);
  const safeTotal = Math.max(1, data.total);
  let acc = 0;
  const segs = data.parts.map((p) => {
    const s = { start: acc, len: (p.value / safeTotal) * 100 };
    acc += s.len;
    return s;
  });
  const big = data.parts.reduce(
    (b, p, j) => (p.value > (data.parts[b]?.value ?? 0) ? j : b),
    0,
  );
  const k = focus < 0 ? big : focus;
  const p = data.parts[k];

  return (
    <>
      <header className="mb-3.5 flex min-h-8 items-center">
        <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
          {data.label}
          <InfoDot text="Proporsi metode pembayaran DOKU & kanal pengiriman." />
        </h2>
      </header>
      <div className="grid grid-cols-[minmax(0,1fr)_168px] items-center gap-[18px] max-sm:grid-cols-1">
        <div className="min-w-0">
          <p className="text-[26px] font-semibold leading-[1.1] tracking-[-0.025em]">
            <Count value={data.total} format={num} duration={1.0} delay={first.current ? 0.5 : 0.05} />
          </p>
          <p className="cb-faint mt-1.5 flex items-center gap-1.5 text-[12.5px]">
            transaksi DOKU <Delta v={data.delta} />
          </p>
          <ul className="m-0 mt-3.5 grid list-none gap-0.5 p-0">
            {data.parts.map((part, i) => (
              <li key={part.label}>
                <button
                  type="button"
                  aria-pressed={focus === i}
                  onPointerEnter={() => setFocus(i)}
                  onPointerLeave={() => setFocus(-1)}
                  onFocus={() => setFocus(i)}
                  onBlur={() => setFocus(-1)}
                  onClick={() => setFocus((f) => (f === i ? -1 : i))}
                  className={`-ml-2 flex w-full items-center gap-[9px] rounded-[9px] px-2 py-1.5 transition-[background-color,opacity] duration-200 hover:bg-[var(--cb-well)] ${focus >= 0 && focus !== i ? "opacity-40" : ""}`}
                >
                  <i
                    className="h-2.5 w-2.5 flex-none rounded-[3px]"
                    style={{ background: `var(--cb-c${i + 1})` }}
                  />
                  <span className="cb-muted flex-1 truncate text-left text-[12.5px]">
                    {part.label}
                  </span>
                  <b className="text-[12.5px] font-semibold">{num(part.value)}</b>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div className="relative aspect-square w-[168px] max-sm:row-start-1 max-sm:w-40 max-sm:justify-self-center">
          <svg
            viewBox="0 0 160 160"
            className="block h-full w-full overflow-visible"
            role="img"
            aria-label={data.label}
          >
            <circle cx="80" cy="80" r="62" fill="none" stroke="var(--cb-well)" strokeWidth={20} />
            {segs.map((s, i) => (
              <m.circle
                key={i}
                cx="80"
                cy="80"
                r="62"
                fill="none"
                strokeWidth={20}
                stroke={`var(--cb-c${i + 1})`}
                className="cursor-pointer"
                onPointerEnter={() => setFocus(i)}
                onPointerLeave={() => setFocus(-1)}
                initial={{ pathLength: 0, rotate: -90 }}
                animate={{
                  pathLength: Math.max(0.01, s.len - GAP) / 100,
                  rotate: -90 + (s.start + GAP / 2) * 3.6,
                  opacity: focus < 0 || focus === i ? 1 : 0.32,
                  scale: focus === i ? 1.05 : 1,
                }}
                transition={{
                  pathLength: { duration: 0.9, ease: IN_OUT, delay: 0.35 + i * 0.12 },
                  rotate: { duration: 0.9, ease: IN_OUT, delay: 0.35 + i * 0.12 },
                  default: { duration: 0.35, ease: BACK },
                }}
                style={{ originX: "50%", originY: "50%" }}
              />
            ))}
          </svg>
          <div className="pointer-events-none absolute inset-0 grid place-content-center text-center">
            <b className="text-[24px] font-semibold leading-[1.1] tracking-[-0.03em]">
              {Math.round(((p?.value ?? 0) / safeTotal) * 100)}%
            </b>
            <small className="cb-faint max-w-[92px] truncate text-xs">{p?.label}</small>
          </div>
        </div>
      </div>
    </>
  );
});

/* =========================================================================
   Views: Dashboard, Orders, Products, DOKU & Settings
   ========================================================================= */
const DashboardView = memo(function DashboardView({
  data,
  onGo,
  toast,
}: {
  data: BemDashboardPayload;
  onGo: (v: BemView) => void;
  toast: (t: string) => void;
}) {
  const [scope, setScope] = useState<BemScope>("all");
  const [exported, setExported] = useState(false);

  const k = data.kpi[scope];
  const series =
    scope === "all"
      ? data.revenue_series.all
      : scope === "online"
        ? data.revenue_series.online
        : data.revenue_series.pickup;
  const orderCounts =
    scope === "all"
      ? data.revenue_series.orders_all
      : scope === "online"
        ? data.revenue_series.orders_online
        : data.revenue_series.orders_pickup;
  const last3 = series.slice(-3);

  const doExport = () => {
    const rows: (string | number)[][] = [
      [data.store.name, `Laporan Dashboard (${scope})`],
      [],
      ["Metrik", "Nilai"],
      ["Pesanan Berjalan", k.active_sales],
      ["Total Omzet Lunas", k.revenue],
      ["Unit Terjual", k.units_sold],
      ["Rasio Pembayaran Sukses", pct(k.paid_rate, 1)],
      ["Skor Performa", k.score],
      [],
      ["Tanggal", "Omzet (IDR)", "Jumlah Order"],
      ...data.revenue_series.labels.map((lbl, idx) => [
        lbl,
        series[idx] ?? 0,
        orderCounts[idx] ?? 0,
      ]),
    ];
    const csv = rows
      .map((r) =>
        r
          .map((c) => (/[",\n]/.test(String(c)) ? `"${String(c).replace(/"/g, '""')}"` : String(c)))
          .join(","),
      )
      .join("\n");
    try {
      const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = `bem-ssmi-${scope}-laporan.csv`;
      a.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      /* sandbox fallback */
    }
    setExported(true);
    window.setTimeout(() => setExported(false), 1600);
    toast(`Diekspor: bem-ssmi-${scope}-laporan.csv`);
  };

  return (
    <div className="flex flex-col gap-4">
      <m.div
        className="flex flex-wrap items-center justify-between gap-2.5"
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, delay: 0.08 }}
      >
        <div className="cb-noscroll max-sm:w-full max-sm:overflow-x-auto max-sm:[&>div]:w-full max-sm:[&_button]:px-2 max-sm:[&_button]:text-[11.5px]">
          <Segmented tabs label="Kanal penjualan" items={SCOPES} value={scope} onChange={setScope} />
        </div>
        <p className="cb-canvas-sub flex items-center gap-1.5 text-[12.5px] max-md:hidden">
          <Clock size={15} aria-hidden="true" />
          Data SQLite Real-Time • Mode DOKU: {data.store.doku_mode.toUpperCase()}
        </p>
        <div className="flex gap-2 max-sm:w-full">
          <button type="button" className="cb-btn max-sm:flex-1" onClick={() => onGo("orders")}>
            <ShoppingCart size={16} aria-hidden="true" />
            Kelola Pesanan
          </button>
          <button type="button" className="cb-btn cb-btn-ink max-sm:flex-1" onClick={doExport}>
            <m.span
              key={String(exported)}
              initial={{ scale: 0.72 }}
              animate={{ scale: 1 }}
              transition={{ duration: 0.45, ease: BACK }}
              className="inline-flex"
            >
              {exported ? <Check size={16} aria-hidden="true" /> : <Download size={16} aria-hidden="true" />}
            </m.span>
            Ekspor CSV
          </button>
        </div>
      </m.div>

      <div className="@container" role="tabpanel">
        <div className="grid grid-cols-12 gap-4 max-sm:gap-3">
          <section
            aria-label="Ringkasan KPI"
            className="col-span-12 grid grid-cols-2 gap-4 max-sm:gap-2.5 @[760px]:grid-cols-4"
          >
            <KpiTile
              i={0}
              tone="sky"
              label="Total Omzet Lunas"
              tip="Akumulasi transaksi berstatus paid, processing, shipped, dan completed."
              value={k.revenue}
              format={rp}
              delta={k.revenue_delta}
              more="Lihat semua pesanan"
              onMore={() => onGo("orders")}
            >
              <Spark pts={series} delay={0.35} />
            </KpiTile>
            <KpiTile
              i={1}
              tone="mint"
              label="Transaksi Aktif"
              tip="Nilai pesanan berjalan yang sedang menunggu bayar atau proses kirim."
              value={k.active_sales}
              format={rp}
              delta={k.active_delta}
              more="Buka antrean pesanan"
              onMore={() => onGo("orders")}
            >
              <MiniBars values={last3} delay={0.35} />
            </KpiTile>
            <KpiTile
              i={2}
              tone="lemon"
              label="Unit Terjual"
              tip="Jumlah merchandise & tiket terjual dibanding target periode kabinet."
              value={k.units_sold}
              format={num}
              delta={k.units_delta}
              more="Cek stok produk"
              onMore={() => onGo("products")}
            >
              <MiniRing share={k.units_sold / Math.max(1, k.unit_target)} delay={0.35} />
            </KpiTile>
            <KpiTile
              i={3}
              tone="coral"
              label="Rasio Pembayaran DOKU"
              tip="Persentase pesanan yang berhasil terkonfirmasi lunas oleh DOKU."
              value={k.paid_rate}
              format={(n) => pct(n, 1)}
              delta={k.paid_rate_delta}
              points
              more="Audit log DOKU"
              onMore={() => onGo("doku")}
            >
              <Equaliser values={k.eq_bars} delay={0.35} />
            </KpiTile>
          </section>

          <Land
            i={1}
            className="cb-ocean col-span-12 flex flex-col p-5 max-sm:p-4 @[700px]:grid @[700px]:grid-cols-2 @[700px]:items-center @[700px]:gap-x-6 @[1100px]:col-span-4 @[1100px]:flex"
            label="Performa Toko"
          >
            <header className="mb-3.5 flex min-h-8 items-center @[700px]:col-span-2">
              <h2 className="flex items-center gap-1.5 text-[15px] font-semibold">
                Performa Operasional
                <InfoDot text="Skor komposit dari kelancaran fulfillment, verifikasi DOKU, dan ketersediaan stok." />
              </h2>
            </header>
            <Gauge score={k.score} scoreD={k.score_delta} />
            <div className="flex flex-col @[1100px]:contents">
              <AnimatePresence mode="wait" initial={false}>
                <m.div
                  key={k.note_title}
                  className="mt-4 grid gap-1"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6, transition: { duration: 0.18 } }}
                  transition={{ duration: 0.45, ease: BACK }}
                >
                  <h3 className="text-sm font-semibold">{k.note_title}</h3>
                  <p className="cb-muted text-[12.5px]">{k.note_body}</p>
                </m.div>
              </AnimatePresence>
              <button
                type="button"
                onClick={() => onGo("products")}
                className="mt-auto inline-flex items-center gap-1.5 self-start pt-3.5 text-[12.5px] font-semibold underline decoration-[var(--cb-line-2)] underline-offset-[3px] hover:decoration-current"
              >
                Pantau produk &amp; stok menipis <ArrowRight size={14} aria-hidden="true" />
              </button>
            </div>
          </Land>

          <Land i={2} className="cb-pane col-span-12 p-5 max-sm:p-4 @[1100px]:col-span-8" label="Grafik Omzet">
            <RevenueChart
              labels={data.revenue_series.labels}
              values={series}
              orderCounts={orderCounts}
            />
          </Land>

          <Land i={3} className="cb-pane col-span-12 p-5 max-sm:p-4 @[1100px]:col-span-7" label="Heatmap Aktivitas">
            <Heatmap grid={data.heatmap[scope]} />
          </Land>

          <Land i={4} className="cb-pane col-span-12 p-5 max-sm:p-4 @[1100px]:col-span-5" label="Kanal Pembayaran">
            <Donut data={data.channel_split[scope]} />
          </Land>
        </div>
      </div>
    </div>
  );
});

/* =========================================================================
   Orders View + Fulfilment Sheet
   ========================================================================= */
type OrderTab = "all" | BemOrderStatus;
const ORDER_TABS: { id: OrderTab; label: string }[] = [
  { id: "all", label: "Semua" },
  { id: "pending_payment", label: "Menunggu Bayar" },
  { id: "paid", label: "Dibayar" },
  { id: "processing", label: "Dikemas" },
  { id: "shipped", label: "Dikirim" },
  { id: "completed", label: "Selesai" },
];

function StatusDot({ s }: { s: BemOrderStatus }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-[12.5px] font-medium">
      <span
        className="h-2 w-2 rounded-full"
        style={{ background: STATUS_DOT[s] ?? "var(--cb-faint)" }}
        aria-hidden="true"
      />
      {STATUS_LABEL[s] ?? s}
    </span>
  );
}

function OrdersView({
  orders,
  onOpen,
}: {
  orders: BemOrder[];
  onOpen: (invoice: string) => void;
}) {
  const [tab, setTab] = useState<OrderTab>("all");
  const [ch, setCh] = useState<"all" | "online" | "pickup">("all");
  const [q, setQ] = useState("");

  const counts = useMemo(() => {
    const c: Partial<Record<OrderTab, number>> = { all: orders.length };
    FLOW.forEach((s) => {
      c[s] = orders.filter((o) => o.status === s).length;
    });
    return c;
  }, [orders]);

  const shown = orders.filter((o) => {
    if (tab !== "all" && o.status !== tab) return false;
    if (ch !== "all" && o.channel !== ch) return false;
    if (!q.trim()) return true;
    const needle = q.trim().toLowerCase();
    return `${o.invoice_number} ${o.customer_name} ${o.shipping_city} ${o.tracking_number}`
      .toLowerCase()
      .includes(needle);
  });

  const openOrders = orders.filter((o) =>
    ["pending_payment", "paid", "processing"].includes(o.status),
  );
  const readyToShip = orders.filter((o) => ["paid", "processing"].includes(o.status));
  const paidOrders = orders.filter((o) =>
    ["paid", "processing", "shipped", "completed"].includes(o.status),
  );
  const paidRevenue = paidOrders.reduce((s, o) => s + o.total_amount, 0);

  const stats = [
    {
      label: "Perlu Ditindaklanjuti",
      value: openOrders.length,
      f: num,
      meta: `${rp(openOrders.reduce((s, o) => s + o.total_amount, 0))} total berjalan`,
    },
    {
      label: "Siap Kirim / Ambil",
      value: readyToShip.length,
      f: num,
      meta: "Sudah lunas via DOKU",
    },
    {
      label: "Total Omzet Lunas",
      value: paidRevenue,
      f: rp,
      meta: `${paidOrders.length} pesanan terbayar`,
    },
    {
      label: "Rata-rata Order",
      value: paidOrders.length ? paidRevenue / paidOrders.length : 0,
      f: rp,
      meta: "Online & Sekretariat BEM",
    },
  ];

  return (
    <div className="flex flex-col gap-4">
      <section aria-label="Ringkasan Pesanan" className="grid grid-cols-2 gap-4 max-sm:gap-2.5 xl:grid-cols-4">
        {stats.map((s, i) => (
          <m.div
            key={s.label}
            className={`${i === 0 ? "cb-tile cb-sky" : "cb-pane"} grid min-w-0 content-start gap-1.5 rounded-[22px] px-5 py-[18px] max-sm:p-4`}
            initial={{ opacity: 0, y: 18, scale: 0.99 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ duration: 0.65, ease: EXPO, delay: 0.06 + i * 0.05 }}
          >
            <p className="cb-muted text-[12.5px] font-semibold">{s.label}</p>
            <p className="text-[24px] font-semibold leading-[1.1] tracking-[-0.025em] max-sm:text-[19px]">
              <Count value={s.value} format={s.f} duration={0.9} delay={0.18} />
            </p>
            <p className="cb-faint truncate text-[12.5px]">{s.meta}</p>
          </m.div>
        ))}
      </section>

      <m.div
        className="grid gap-3"
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, delay: 0.18 }}
      >
        <div className="cb-noscroll -m-[3px] overflow-x-auto p-[3px]">
          <div className="min-w-max">
            <Segmented tabs label="Status pesanan" items={ORDER_TABS} value={tab} onChange={setTab} counts={counts} />
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Kanal">
            {(
              [
                ["all", "Semua Kanal"],
                ["online", "Kurir Online"],
                ["pickup", "Ambil Sekretariat"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                aria-pressed={ch === id}
                onClick={() => setCh(id)}
                className={`h-8 rounded-full px-[13px] text-[12.5px] font-semibold transition-colors ${ch === id ? "bg-[var(--cb-pill)] text-[var(--cb-on-pill)] ring-1 ring-[#F4E06D]/55" : "cb-muted bg-[var(--cb-glass-2)] shadow-[inset_0_0_0_1px_var(--cb-line)] hover:text-[var(--cb-text)]"}`}
              >
                {label}
              </button>
            ))}
          </div>
          <label className="relative ml-auto min-w-0 flex-[1_1_220px] sm:max-w-[320px]">
            <span className="sr-only">Cari pesanan</span>
            <Search
              size={16}
              className="cb-faint pointer-events-none absolute left-[13px] top-1/2 -translate-y-1/2"
              aria-hidden="true"
            />
            <input
              className="cb-input rounded-full pl-9 max-md:text-base"
              placeholder="Invoice, pembeli, kota, atau resi"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </label>
          <a href="/admin/pesanan" className="cb-btn cb-btn-sm">
            Tabel Lengkap <ExternalLink size={14} aria-hidden="true" />
          </a>
        </div>
      </m.div>

      <Land i={3} className="cb-pane overflow-hidden" label="Daftar Pesanan">
        <div className="cb-scroll overflow-x-auto">
          <table className="w-full border-collapse text-[13.5px]">
            <thead>
              <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                <th className="whitespace-nowrap border-b border-[var(--cb-line)] py-2.5 pl-5 pr-3.5 font-semibold">
                  Invoice
                </th>
                <th className="whitespace-nowrap border-b border-[var(--cb-line)] px-3.5 py-2.5 font-semibold">
                  Pembeli
                </th>
                <th className="whitespace-nowrap border-b border-[var(--cb-line)] px-3.5 py-2.5 font-semibold max-md:hidden">
                  Kurir / Resi
                </th>
                <th className="whitespace-nowrap border-b border-[var(--cb-line)] px-3.5 py-2.5 font-semibold max-lg:hidden">
                  DOKU
                </th>
                <th className="whitespace-nowrap border-b border-[var(--cb-line)] px-3.5 py-2.5 text-right font-semibold">
                  Total
                </th>
                <th className="whitespace-nowrap border-b border-[var(--cb-line)] py-2.5 pl-3.5 pr-5 font-semibold max-sm:hidden">
                  Status
                </th>
              </tr>
            </thead>
            <tbody>
              {shown.map((o) => (
                <tr
                  key={o.invoice_number}
                  tabIndex={0}
                  onClick={() => onOpen(o.invoice_number)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onOpen(o.invoice_number);
                    }
                  }}
                  className="cb-row cursor-pointer border-b border-[var(--cb-line)] last:border-b-0 focus-visible:outline-offset-[-2px]"
                >
                  <td className="h-[54px] whitespace-nowrap py-2 pl-5 pr-3.5 font-semibold max-sm:pl-3.5">
                    <div>{o.invoice_number}</div>
                    <small className="cb-faint block font-normal text-xs">{o.created_at}</small>
                    <span className="mt-1 inline-flex sm:hidden">
                      <StatusDot s={o.status} />
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2">
                    <span className="flex items-center gap-2.5 leading-[1.3]">
                      <Avatar name={o.customer_name} size={28} />
                      <span className="min-w-0">
                        <b className="block font-semibold">{o.customer_name}</b>
                        <small className="cb-faint block text-xs">
                          {o.shipping_city}, {o.shipping_province}
                        </small>
                      </span>
                    </span>
                  </td>
                  <td className="cb-muted whitespace-nowrap px-3.5 py-2 max-md:hidden">
                    <span className="inline-flex items-center gap-1.5">
                      {o.channel === "online" ? (
                        <Truck size={14} aria-hidden="true" />
                      ) : (
                        <Store size={14} aria-hidden="true" />
                      )}
                      {o.courier_code}
                    </span>
                    {o.tracking_number ? (
                      <small className="cb-faint block font-mono text-[11px]">{o.tracking_number}</small>
                    ) : null}
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2 max-lg:hidden">
                    <span className="cb-well rounded-full px-2.5 py-0.5 text-[11.5px] font-semibold">
                      {o.payment_channel || o.payment_method_pref || "ALL"}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2 text-right font-semibold">
                    {rp(o.total_amount)}
                  </td>
                  <td className="whitespace-nowrap py-2 pl-3.5 pr-5 max-sm:hidden">
                    <StatusDot s={o.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!shown.length && (
            <div className="cb-muted grid place-items-center gap-1.5 px-4 py-12 text-center">
              <b className="font-semibold text-[var(--cb-text)]">Tidak ada pesanan yang cocok</b>
              <span>Ubah filter status atau hapus kata pencarian.</span>
            </div>
          )}
        </div>
      </Land>
    </div>
  );
}

/* =========================================================================
   Order Fulfilment Side Sheet (Persists Status + Resi to Flask SQLite)
   ========================================================================= */
function Sheet({
  open,
  onClose,
  title,
  children,
  footer,
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const t = window.setTimeout(() => closeRef.current?.focus(), 60);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(t);
      window.removeEventListener("keydown", onKey);
    };
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[70]">
          <m.div
            className="absolute inset-0 bg-[rgba(14,24,32,.28)] backdrop-blur-[4px] [.cb[data-theme=dark]_&]:bg-black/60"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            onClick={onClose}
          />
          <m.div
            role="dialog"
            aria-modal="true"
            className="cb-float absolute bottom-3 right-3 top-3 flex w-[min(490px,calc(100vw-24px))] flex-col overflow-hidden rounded-[28px] max-sm:inset-0 max-sm:w-full max-sm:rounded-none"
            initial={{ x: "105%" }}
            animate={{ x: 0 }}
            exit={{ x: "105%" }}
            transition={{ duration: 0.45, ease: EXPO }}
          >
            <div className="flex items-center gap-2.5 border-b border-[var(--cb-line)] px-[22px] py-5">
              <h2 className="text-[20px] font-bold tracking-[-0.02em]">{title}</h2>
              <button
                ref={closeRef}
                type="button"
                onClick={onClose}
                aria-label="Tutup"
                className="cb-muted ml-auto grid h-9 w-9 place-items-center rounded-full transition-colors hover:bg-[var(--cb-well)] hover:text-[var(--cb-text)]"
              >
                <X size={18} aria-hidden="true" />
              </button>
            </div>
            <div className="cb-scroll grid flex-1 content-start gap-[18px] overflow-y-auto p-[22px]">
              {children}
            </div>
            {footer && (
              <div className="flex flex-wrap items-center justify-end gap-2 border-t border-[var(--cb-line)] px-[22px] py-3.5 max-sm:pb-[max(14px,env(safe-area-inset-bottom))]">
                {footer}
              </div>
            )}
          </m.div>
        </div>
      )}
    </AnimatePresence>
  );
}

function OrderSheet({
  order,
  onClose,
  onSaveOrder,
}: {
  order: BemOrder | null;
  onClose: () => void;
  onSaveOrder: (
    invoice: string,
    payload: { status: BemOrderStatus; tracking_number: string; notes: string },
  ) => Promise<void>;
}) {
  const [status, setStatus] = useState<BemOrderStatus>("pending_payment");
  const [resi, setResi] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!order) return;
    setStatus(order.status);
    setResi(order.tracking_number || "");
    setNotes(order.notes || "");
  }, [order]);

  const reach = order ? Math.max(0, FLOW.indexOf(order.status)) : 0;

  const handleSave = async () => {
    if (!order) return;
    setSaving(true);
    try {
      await onSaveOrder(order.invoice_number, {
        status,
        tracking_number: resi,
        notes,
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <Sheet
      open={!!order}
      onClose={onClose}
      title={order ? order.invoice_number : "Pesanan"}
      footer={
        order && (
          <>
            <a
              href={`/admin/pesanan/${order.invoice_number}/label`}
              target="_blank"
              rel="noreferrer"
              className="cb-btn cb-btn-sm mr-auto"
            >
              Cetak Label <ExternalLink size={13} aria-hidden="true" />
            </a>
            <button type="button" className="cb-btn cb-btn-ghost cb-btn-sm" onClick={onClose}>
              Tutup
            </button>
            <button
              type="button"
              className="cb-btn cb-btn-ink cb-btn-sm"
              disabled={saving}
              onClick={handleSave}
            >
              {saving ? "Menyimpan..." : "Simpan Status & Resi"}
            </button>
          </>
        )
      }
    >
      {order && (
        <>
          <div className="cb-faint flex flex-wrap items-center gap-x-3 gap-y-1 text-[12.5px]">
            <StatusDot s={order.status} />
            <span>{order.created_at}</span>
            <span className="inline-flex items-center gap-1.5">
              {order.channel === "online" ? (
                <Globe size={14} aria-hidden="true" />
              ) : (
                <Store size={14} aria-hidden="true" />
              )}
              {order.channel === "online" ? "Kurir Online" : "Ambil Sekretariat"}
            </span>
          </div>

          <ol className="relative m-0 grid list-none grid-cols-5 p-0">
            <span
              className="cb-well absolute left-[10%] right-[10%] top-[13px] h-[3px] rounded-full"
              aria-hidden="true"
            >
              <m.span
                className="block h-full origin-left rounded-full bg-[var(--cb-primary)]"
                initial={{ scaleX: 0 }}
                animate={{ scaleX: reach / 4 }}
                transition={{ duration: 0.6, ease: EXPO, delay: 0.15 }}
              />
            </span>
            {FLOW.map((s, i) => {
              const done = i <= reach;
              return (
                <li
                  key={s}
                  className="relative grid justify-items-center gap-1.5 text-center"
                >
                  <span
                    className={`grid h-7 w-7 place-items-center rounded-full text-[11px] font-bold ${done ? "bg-[var(--cb-pill)] text-[var(--cb-on-pill)]" : "bg-[var(--cb-surface)] shadow-[inset_0_0_0_1.5px_var(--cb-line-2)] cb-faint"}`}
                  >
                    {done ? <Check size={14} strokeWidth={2.6} aria-hidden="true" /> : i + 1}
                  </span>
                  <span className={`text-[10.5px] ${i === reach ? "font-semibold" : "cb-faint"}`}>
                    {STATUS_LABEL[s]}
                  </span>
                </li>
              );
            })}
          </ol>

          <section className="grid gap-3 border-t border-[var(--cb-line)] pt-4">
            <h3 className="text-[14.5px] font-semibold">Item Pesanan</h3>
            <ul className="m-0 grid list-none gap-2.5 p-0">
              {order.items.map((it) => (
                <li key={`${it.sku}-${it.variant_label}`} className="flex items-center gap-3">
                  <img
                    src={it.image_url || "/static/images/products/kaos-ssmi.png"}
                    alt={it.product_name}
                    className="h-10 w-10 rounded-xl border border-[var(--cb-line)] object-cover"
                  />
                  <span className="min-w-0 flex-1">
                    <b className="block truncate font-semibold">{it.product_name}</b>
                    <small className="cb-faint text-xs">
                      {it.quantity} × {rp(it.unit_price)}
                      {it.variant_label ? ` · ${it.variant_label}` : ""}
                    </small>
                  </span>
                  <b className="font-semibold">{rp(it.subtotal)}</b>
                </li>
              ))}
            </ul>
            <dl className="m-0 grid gap-1 text-[13px]">
              <div className="cb-muted flex justify-between">
                <dt>Subtotal</dt>
                <dd className="m-0">{rp(order.subtotal)}</dd>
              </div>
              <div className="cb-muted flex justify-between">
                <dt>
                  Ongkir ({order.courier_code} {order.courier_service})
                </dt>
                <dd className="m-0">{order.shipping_cost ? rp(order.shipping_cost) : "Gratis"}</dd>
              </div>
              {order.discount_amount > 0 && (
                <div className="flex justify-between text-[var(--cb-up)]">
                  <dt>Diskon ({order.voucher_code})</dt>
                  <dd className="m-0">−{rp(order.discount_amount)}</dd>
                </div>
              )}
              <div className="flex justify-between border-t border-dashed border-[var(--cb-line-2)] pt-2 text-[15px] font-semibold">
                <dt>Total Tagihan</dt>
                <dd className="m-0">{rp(order.total_amount)}</dd>
              </div>
            </dl>
          </section>

          <section className="grid gap-3 border-t border-[var(--cb-line)] pt-4">
            <h3 className="text-[14.5px] font-semibold">Update Fulfillment &amp; Resi</h3>
            <label className="grid gap-1">
              <span className="cb-muted text-xs font-semibold">Status Pesanan</span>
              <select
                className="cb-input"
                value={status}
                onChange={(e) => setStatus(e.target.value as BemOrderStatus)}
              >
                {Object.entries(STATUS_LABEL).map(([val, lbl]) => (
                  <option key={val} value={val}>
                    {lbl}
                  </option>
                ))}
              </select>
            </label>
            <label className="grid gap-1">
              <span className="cb-muted text-xs font-semibold">Nomor Resi Pengiriman</span>
              <input
                className="cb-input"
                value={resi}
                placeholder="Contoh: JNE-018299481201"
                onChange={(e) => setResi(e.target.value)}
              />
            </label>
            <label className="grid gap-1">
              <span className="cb-muted text-xs font-semibold">Catatan Internal / Pembeli</span>
              <input
                className="cb-input"
                value={notes}
                placeholder="Catatan pengiriman atau pengambilan di sekretariat"
                onChange={(e) => setNotes(e.target.value)}
              />
            </label>
          </section>
        </>
      )}
    </Sheet>
  );
}

/* =========================================================================
   Products View (Live Inventory + Quick Toggles)
   ========================================================================= */
function ProductsView({
  products,
  onToggle,
}: {
  products: BemProduct[];
  onToggle: (id: number, field: "is_active" | "is_flash_sale") => Promise<void>;
}) {
  const [q, setQ] = useState("");
  const [onlyLow, setOnlyLow] = useState(false);

  const shown = products.filter((p) => {
    if (onlyLow && p.stock > 10) return false;
    if (!q.trim()) return true;
    return `${p.name} ${p.sku} ${p.category_name}`.toLowerCase().includes(q.trim().toLowerCase());
  });

  const lowCount = products.filter((p) => p.is_active && p.stock <= 10).length;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          onClick={() => setOnlyLow((v) => !v)}
          className={`cb-btn cb-btn-sm ${onlyLow ? "cb-btn-ink" : ""}`}
        >
          <TriangleAlert size={14} aria-hidden="true" />
          Stok Menipis ({lowCount})
        </button>
        <label className="relative ml-auto min-w-0 flex-[1_1_220px] sm:max-w-[300px]">
          <Search
            size={16}
            className="cb-faint pointer-events-none absolute left-[13px] top-1/2 -translate-y-1/2"
            aria-hidden="true"
          />
          <input
            className="cb-input rounded-full pl-9"
            placeholder="Cari nama produk, SKU, kategori"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </label>
        <a href="/admin/produk/tambah" className="cb-btn cb-btn-ink cb-btn-sm">
          <Plus size={15} aria-hidden="true" /> Tambah Produk
        </a>
        <a href="/admin/produk" className="cb-btn cb-btn-sm">
          Kelola Lengkap <ExternalLink size={14} aria-hidden="true" />
        </a>
      </div>

      <Land i={1} className="cb-pane overflow-hidden" label="Inventori Produk">
        <div className="cb-scroll overflow-x-auto">
          <table className="w-full border-collapse text-[13.5px]">
            <thead>
              <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                <th className="border-b border-[var(--cb-line)] py-2.5 pl-5 pr-3.5 font-semibold">
                  Produk
                </th>
                <th className="border-b border-[var(--cb-line)] px-3.5 py-2.5 font-semibold max-md:hidden">
                  Kategori
                </th>
                <th className="border-b border-[var(--cb-line)] px-3.5 py-2.5 text-right font-semibold">
                  Harga
                </th>
                <th className="border-b border-[var(--cb-line)] px-3.5 py-2.5 text-right font-semibold">
                  Stok
                </th>
                <th className="border-b border-[var(--cb-line)] px-3.5 py-2.5 text-right font-semibold max-sm:hidden">
                  Terjual
                </th>
                <th className="border-b border-[var(--cb-line)] py-2.5 pl-3.5 pr-5 text-right font-semibold">
                  Aksi Cepat
                </th>
              </tr>
            </thead>
            <tbody>
              {shown.map((p) => (
                <tr
                  key={p.id}
                  className="cb-row border-b border-[var(--cb-line)] last:border-b-0"
                >
                  <td className="py-2.5 pl-5 pr-3.5">
                    <div className="flex items-center gap-3">
                      <img
                        src={p.image_url || "/static/images/products/kaos-ssmi.png"}
                        alt={p.name}
                        className="h-10 w-10 rounded-xl border border-[var(--cb-line)] object-cover"
                      />
                      <div className="min-w-0">
                        <div className="truncate font-semibold">{p.name}</div>
                        <small className="cb-faint font-mono text-xs">
                          {p.sku} · {p.variant_count} varian
                        </small>
                      </div>
                    </div>
                  </td>
                  <td className="cb-muted whitespace-nowrap px-3.5 py-2.5 max-md:hidden">
                    {p.category_name}
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2.5 text-right font-semibold">
                    {rp(p.price)}
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2.5 text-right">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${p.stock <= 5 ? "bg-[var(--cb-down-soft)] text-[var(--cb-down)]" : p.stock <= 15 ? "bg-[var(--cb-warn-soft)] text-[var(--cb-warn)]" : "bg-[var(--cb-up-soft)] text-[var(--cb-up)]"}`}
                    >
                      {p.stock}
                    </span>
                  </td>
                  <td className="cb-muted whitespace-nowrap px-3.5 py-2.5 text-right max-sm:hidden">
                    {num(p.sold_count)}
                  </td>
                  <td className="py-2.5 pl-3.5 pr-5 text-right max-sm:pr-3.5">
                    <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                      <button
                        type="button"
                        onClick={() => onToggle(p.id, "is_flash_sale")}
                        className={`inline-flex h-7 items-center gap-1 rounded-full px-2.5 text-xs font-semibold ${p.is_flash_sale ? "bg-[var(--cb-down-soft)] text-[var(--cb-down)]" : "cb-well cb-muted"}`}
                      >
                        <Zap size={12} aria-hidden="true" />
                        {p.is_flash_sale ? "Flash ON" : "Flash OFF"}
                      </button>
                      <button
                        type="button"
                        onClick={() => onToggle(p.id, "is_active")}
                        className={`inline-flex h-7 items-center rounded-full px-2.5 text-xs font-semibold ${p.is_active ? "bg-[var(--cb-up-soft)] text-[var(--cb-up)]" : "cb-well cb-muted"}`}
                      >
                        {p.is_active ? "Aktif" : "Arsip"}
                      </button>
                      <a
                        href={`/admin/produk/${p.id}/edit`}
                        className="cb-btn cb-btn-sm h-7 px-2.5 text-xs"
                      >
                        Edit
                      </a>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Land>
    </div>
  );
}

/* =========================================================================
   DOKU Webhook & Diagnostic View
   ========================================================================= */
function DokuView({
  txs,
  vouchers,
  dokuMode,
  toast,
}: {
  txs: BemDokuTx[];
  vouchers: BemVoucher[];
  dokuMode: string;
  toast: (t: string) => void;
}) {
  const [diagOut, setDiagOut] = useState<string>(
    'Klik "Uji Signature HMAC-SHA256" untuk memverifikasi Digest SHA-256 dan Signature DOKU Checkout v1.',
  );
  const [testing, setTesting] = useState(false);

  const runSigTest = async () => {
    setTesting(true);
    try {
      const res = await fetch("/admin/doku/test-signature", {
        method: "POST",
        headers: { "X-CSRF-Token": getCsrfToken() },
      });
      const json = await res.json();
      setDiagOut(JSON.stringify(json, null, 2));
      toast("Signature HMAC-SHA256 berhasil diverifikasi");
    } catch {
      toast("Gagal menghubungi endpoint diagnostik DOKU");
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="grid gap-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <Land i={0} className="cb-pane grid gap-4 p-5" label="Diagnostik Signature DOKU">
          <header className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 text-[16px] font-semibold">
                <ShieldCheck size={18} aria-hidden="true" /> Diagnostik Kriptografi DOKU
              </h2>
              <p className="cb-faint text-[12.5px]">
                Mode Aktif: <b>{dokuMode.toUpperCase()}</b> · Checkout API v1
              </p>
            </div>
            <button
              type="button"
              onClick={runSigTest}
              disabled={testing}
              className="cb-btn cb-btn-ink cb-btn-sm"
            >
              <KeyRound size={14} aria-hidden="true" />
              {testing ? "Menguji..." : "Uji Signature HMAC-SHA256"}
            </button>
          </header>
          <pre className="cb-scroll max-h-[240px] overflow-auto rounded-[16px] bg-[#0f172a] p-4 font-mono text-[11.5px] leading-relaxed text-slate-200">
            {diagOut}
          </pre>
        </Land>

        <Land i={1} className="cb-pane grid gap-3 p-5" label="Voucher Promo Aktif">
          <header className="flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-[16px] font-semibold">
              <Ticket size={18} aria-hidden="true" /> Voucher Promo Aktif
            </h2>
            <a href="/admin/voucher" className="cb-btn cb-btn-sm">
              Kelola Voucher <ExternalLink size={13} aria-hidden="true" />
            </a>
          </header>
          <ul className="m-0 grid list-none gap-2.5 p-0">
            {vouchers.map((v) => (
              <li
                key={v.id}
                className="flex items-center justify-between gap-3 rounded-[14px] bg-[var(--cb-glass-2)] px-3.5 py-2.5 shadow-[inset_0_0_0_1px_var(--cb-line)]"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <code className="font-mono text-[13px] font-bold">{v.code}</code>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10.5px] font-semibold ${v.is_active ? "bg-[var(--cb-up-soft)] text-[var(--cb-up)]" : "cb-well cb-faint"}`}
                    >
                      {v.is_active ? "Aktif" : "Nonaktif"}
                    </span>
                  </div>
                  <p className="cb-faint truncate text-xs">{v.title}</p>
                </div>
                <div className="text-right text-xs">
                  <b>
                    {v.discount_type === "percent"
                      ? `${v.discount_value}%`
                      : rp(v.discount_value)}
                  </b>
                  <div className="cb-faint">
                    {v.used_count}/{v.usage_limit} dipakai
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </Land>
      </div>

      <Land i={2} className="cb-pane overflow-hidden" label="Riwayat Transaksi DOKU">
        <header className="flex items-center justify-between border-b border-[var(--cb-line)] px-5 py-4">
          <h2 className="text-[15px] font-semibold">Riwayat Transaksi &amp; Verifikasi Webhook DOKU</h2>
          <a href="/admin/doku-logs" className="cb-btn cb-btn-sm">
            Audit Log Lengkap <ExternalLink size={13} aria-hidden="true" />
          </a>
        </header>
        <div className="cb-scroll overflow-x-auto">
          <table className="w-full border-collapse text-[13.5px]">
            <thead>
              <tr className="cb-muted bg-[var(--cb-surface-2)] text-left text-xs">
                <th className="border-b border-[var(--cb-line)] py-2.5 pl-5 pr-3.5 font-semibold">
                  Invoice
                </th>
                <th className="border-b border-[var(--cb-line)] px-3.5 py-2.5 font-semibold">
                  Mode &amp; Channel
                </th>
                <th className="border-b border-[var(--cb-line)] px-3.5 py-2.5 font-semibold max-md:hidden">
                  Request-Id
                </th>
                <th className="border-b border-[var(--cb-line)] px-3.5 py-2.5 text-right font-semibold">
                  Nominal
                </th>
                <th className="border-b border-[var(--cb-line)] px-3.5 py-2.5 font-semibold">
                  Signature
                </th>
                <th className="border-b border-[var(--cb-line)] py-2.5 pl-3.5 pr-5 font-semibold">
                  Status
                </th>
              </tr>
            </thead>
            <tbody>
              {txs.map((tx) => (
                <tr key={tx.id} className="cb-row border-b border-[var(--cb-line)] last:border-b-0">
                  <td className="py-2.5 pl-5 pr-3.5 font-semibold">{tx.invoice_number}</td>
                  <td className="px-3.5 py-2.5">
                    {tx.mode.toUpperCase()} · {tx.payment_method || "ALL"}
                  </td>
                  <td className="cb-faint px-3.5 py-2.5 font-mono text-xs max-md:hidden">
                    {tx.request_id}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold">{rp(tx.amount)}</td>
                  <td className="px-3.5 py-2.5">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${tx.signature_verified ? "bg-[var(--cb-up-soft)] text-[var(--cb-up)]" : "bg-[var(--cb-warn-soft)] text-[var(--cb-warn)]"}`}
                    >
                      {tx.signature_verified ? "HMACSHA256 Valid" : "Menunggu Webhook"}
                    </span>
                  </td>
                  <td className="py-2.5 pl-3.5 pr-5 font-semibold">{tx.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Land>
    </div>
  );
}

/* =========================================================================
   Settings View (Theme + Palette + Store Info to SQLite)
   ========================================================================= */
function SettingsView({
  theme,
  palette,
  onTheme,
  onPalette,
  store,
  onSaveStore,
}: {
  theme: CorbelTheme;
  palette: CorbelPalette;
  onTheme: (t: CorbelTheme, el?: HTMLElement | null) => void;
  onPalette: (p: CorbelPalette) => void;
  store: BemDashboardPayload["store"];
  onSaveStore: (patch: Partial<BemDashboardPayload["store"]>) => Promise<void>;
}) {
  const [name, setName] = useState(store.name);
  const [tagline, setTagline] = useState(store.tagline);
  const [email, setEmail] = useState(store.email);
  const [phone, setPhone] = useState(store.phone);
  const [originCity, setOriginCity] = useState(store.origin_city);
  const [address, setAddress] = useState(store.address);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setName(store.name);
    setTagline(store.tagline);
    setEmail(store.email);
    setPhone(store.phone);
    setOriginCity(store.origin_city);
    setAddress(store.address);
  }, [store]);

  const submitStore = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await onSaveStore({
        name,
        tagline,
        email,
        phone,
        origin_city: originCity,
        address,
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="grid gap-4">
      <Land i={0} className="cb-pane grid gap-4 p-5" label="Tampilan Dashboard">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[16px] font-semibold">Tampilan &amp; Palet Warna</h2>
            <p className="cb-faint text-[13px]">
              Disimpan di browser perangkat ini, langsung aktif tanpa reload.
            </p>
          </div>
          <Segmented<CorbelTheme>
            items={[
              { id: "light", label: "Terang" },
              { id: "dark", label: "Gelap" },
            ]}
            value={theme}
            label="Tema"
            onChange={(t) =>
              onTheme(t, document.activeElement instanceof HTMLElement ? document.activeElement : null)
            }
          />
        </div>
        <div className="grid grid-cols-2 gap-2.5 border-t border-[var(--cb-line)] pt-4 sm:grid-cols-4">
          {PALETTE_OPTS.map((p) => {
            const on = p.id === palette;
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => onPalette(p.id)}
                className={`flex items-center gap-2.5 rounded-[14px] p-2.5 text-[13px] font-semibold transition-all ${on ? "bg-[var(--cb-glass-3)] shadow-[inset_0_0_0_1.5px_var(--cb-text)]" : "bg-[var(--cb-glass-2)] shadow-[inset_0_0_0_1px_var(--cb-line-2)] hover:bg-[var(--cb-glass-3)]"}`}
              >
                <span className="grid h-8 w-8 flex-none grid-cols-2 overflow-hidden rounded-[10px] shadow-[inset_0_0_0_1px_rgba(0,0,0,.08)]">
                  {p.sw.map((c) => (
                    <i key={c} style={{ background: c }} />
                  ))}
                </span>
                {p.label}
                {on && (
                  <span className="ml-auto grid h-5 w-5 place-items-center rounded-full bg-[var(--cb-pill)] text-[var(--cb-on-pill)]">
                    <Check size={12} strokeWidth={2.8} aria-hidden="true" />
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </Land>

      <Land i={1} className="cb-pane p-5" label="Profil Toko BEM">
        <form onSubmit={submitStore} className="grid gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-[16px] font-semibold">Profil Toko &amp; Sekretariat</h2>
              <p className="cb-faint text-[13px]">
                Tersimpan langsung ke SQLite dan tampil di Storefront &amp; Invoice.
              </p>
            </div>
            <a href="/admin/pengaturan" className="cb-btn cb-btn-sm">
              Pengaturan DOKU Lengkap <ExternalLink size={13} aria-hidden="true" />
            </a>
          </div>
          <div className="grid gap-3.5 sm:grid-cols-2">
            <label className="grid gap-1 sm:col-span-2">
              <span className="cb-muted text-xs font-semibold">Nama Toko</span>
              <input className="cb-input" value={name} onChange={(e) => setName(e.target.value)} required />
            </label>
            <label className="grid gap-1 sm:col-span-2">
              <span className="cb-muted text-xs font-semibold">Tagline</span>
              <input className="cb-input" value={tagline} onChange={(e) => setTagline(e.target.value)} />
            </label>
            <label className="grid gap-1">
              <span className="cb-muted text-xs font-semibold">Email Resmi</span>
              <input className="cb-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
            <label className="grid gap-1">
              <span className="cb-muted text-xs font-semibold">Telepon / WhatsApp</span>
              <input className="cb-input" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </label>
            <label className="grid gap-1">
              <span className="cb-muted text-xs font-semibold">Kota Asal Kirim</span>
              <input className="cb-input" value={originCity} onChange={(e) => setOriginCity(e.target.value)} />
            </label>
            <label className="grid gap-1">
              <span className="cb-muted text-xs font-semibold">Alamat Sekretariat</span>
              <input className="cb-input" value={address} onChange={(e) => setAddress(e.target.value)} />
            </label>
          </div>
          <div className="flex justify-end">
            <button type="submit" disabled={saving} className="cb-btn cb-btn-ink">
              {saving ? "Menyimpan..." : "Simpan Profil Toko"}
            </button>
          </div>
        </form>
      </Land>
    </div>
  );
}

/* =========================================================================
   Main Shell Component: BemAdminDashboard
   ========================================================================= */
export default function BemAdminDashboard({ initialData }: { initialData: BemDashboardPayload }) {
  const reduce = useReducedMotion();
  const rootRef = useRef<HTMLDivElement>(null);
  const mainRef = useRef<HTMLElement>(null);

  const [data, setData] = useState<BemDashboardPayload>(initialData);
  const [theme, setTheme] = useState<CorbelTheme>(() => {
    try {
      return (localStorage.getItem("bem_cb_theme") as CorbelTheme) || "light";
    } catch {
      return "light";
    }
  });
  const [palette, setPaletteState] = useState<CorbelPalette>(() => {
    try {
      return (localStorage.getItem("bem_cb_palette_v2") as CorbelPalette) || "bemssmi";
    } catch {
      return "bemssmi";
    }
  });

  const [view, setView] = useState<BemView>("dashboard");
  const [openInvoice, setOpenInvoice] = useState<string | null>(null);
  const [bell, setBell] = useState(false);
  const [unread, setUnread] = useState<Set<string>>(
    () => new Set(initialData.notices.map((n) => n.id)),
  );
  const [refreshing, setRefreshing] = useState(false);
  const [toasts, setToasts] = useState<{ id: number; text: string }[]>([]);

  const toast = useCallback((text: string) => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t.slice(-2), { id, text }]);
    window.setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 2800);
  }, []);

  const setPalette = (p: CorbelPalette) => {
    setPaletteState(p);
    try {
      localStorage.setItem("bem_cb_palette_v2", p);
    } catch {
      /* ignore */
    }
  };

  const setThemeTo = (next: CorbelTheme, btn?: HTMLElement | null) => {
    if (next === theme) return;
    const flip = () => {
      if (rootRef.current) rootRef.current.dataset.theme = next;
      setTheme(next);
      try {
        localStorage.setItem("bem_cb_theme", next);
      } catch {
        /* ignore */
      }
    };
    const doc = document as Document & {
      startViewTransition?: (cb: () => void) => { ready: Promise<void> };
    };
    if (!doc.startViewTransition || reduce || !btn) {
      flip();
      return;
    }
    const r = btn.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const end = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y),
    );
    doc
      .startViewTransition(flip)
      .ready.then(() => {
        document.documentElement.animate(
          { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${end}px at ${x}px ${y}px)`] },
          {
            duration: 560,
            easing: "cubic-bezier(.65,0,.35,1)",
            pseudoElement: "::view-transition-new(root)",
          },
        );
      })
      .catch(() => {});
  };

  const refreshData = useCallback(async () => {
    setRefreshing(true);
    try {
      const res = await fetch("/admin/api/dashboard");
      if (res.ok) {
        const next = (await res.json()) as BemDashboardPayload;
        setData(next);
        toast("Data SQLite diperbarui");
      }
    } finally {
      setRefreshing(false);
    }
  }, [toast]);

  const handleSaveOrder = async (
    invoice: string,
    payload: { status: BemOrderStatus; tracking_number: string; notes: string },
  ) => {
    const res = await fetch(`/admin/api/orders/${encodeURIComponent(invoice)}/update`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": getCsrfToken(),
      },
      body: JSON.stringify(payload),
    });
    const json = await res.json();
    if (!res.ok || !json.ok) {
      toast(json.error || "Gagal menyimpan perubahan pesanan");
      return;
    }
    setData(json.dashboard as BemDashboardPayload);
    setOpenInvoice(null);
    toast(`Pesanan ${invoice} diperbarui`);
  };

  const handleToggleProduct = async (id: number, field: "is_active" | "is_flash_sale") => {
    const res = await fetch(`/admin/api/products/${id}/toggle`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": getCsrfToken(),
      },
      body: JSON.stringify({ field }),
    });
    const json = await res.json();
    if (res.ok && json.ok) {
      setData(json.dashboard as BemDashboardPayload);
      toast("Status produk diperbarui");
    }
  };

  const handleSaveStore = async (patch: Partial<BemDashboardPayload["store"]>) => {
    const res = await fetch("/admin/api/settings", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": getCsrfToken(),
      },
      body: JSON.stringify(patch),
    });
    const json = await res.json();
    if (res.ok && json.ok) {
      setData(json.dashboard as BemDashboardPayload);
      toast("Pengaturan toko disimpan ke SQLite");
    } else {
      toast(json.error || "Gagal menyimpan pengaturan");
    }
  };

  const go = useCallback((v: BemView) => {
    setView(v);
    setBell(false);
    mainRef.current?.scrollTo({ top: 0 });
  }, []);

  useEffect(() => {
    if (!bell) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setBell(false);
    };
    const onDown = (e: PointerEvent) => {
      if (!(e.target as HTMLElement).closest("[data-cb-bell]")) setBell(false);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("pointerdown", onDown);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("pointerdown", onDown);
    };
  }, [bell]);

  const openCount = data.orders.filter((o) =>
    ["pending_payment", "paid", "processing"].includes(o.status),
  ).length;
  const unreadN = unread.size;

  const tabItems: PillItem<BemView>[] = TABS.map((id) => ({
    id,
    label: PAGES[id].label,
    count: id === "orders" ? openCount : undefined,
  }));

  const noticeIcon = (kind: "order" | "stock" | "doku") =>
    kind === "order" ? ShoppingCart : kind === "stock" ? TriangleAlert : CreditCard;

  return (
    <LazyMotion features={domAnimation}>
      <MotionConfig reducedMotion="user">
        <div
          ref={rootRef}
          data-theme={theme}
          data-palette={palette}
          className="cb relative isolate w-full min-w-0 overflow-x-clip lg:min-h-[100dvh]"
        >
          <style>{CORBEL_STYLE}</style>
          <div className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden="true">
            <i />
            <i />
            <i />
          </div>

          <div className="relative mx-auto flex min-h-[100dvh] w-full max-w-[100rem] flex-col">
            {/* Floating Left Dock (lg+) / Bottom Dock (mobile) */}
            <div className="fixed inset-x-0 bottom-[max(12px,env(safe-area-inset-bottom))] z-40 flex justify-center lg:fixed lg:inset-x-auto lg:bottom-0 lg:left-5 lg:top-0 lg:items-center">
              <m.nav
                aria-label="Navigasi cepat admin"
                data-cb-bell=""
                className="relative flex gap-1 rounded-full bg-[var(--cb-dock)] p-1.5 text-[var(--cb-on-dock)] shadow-[0_20px_40px_-18px_rgba(10,20,30,.5)] lg:flex-col lg:p-2 [.cb[data-theme=dark]_&]:shadow-[inset_0_0_0_1px_var(--cb-line),0_20px_40px_-18px_rgba(0,0,0,.6)] [.cb[data-theme=dark]_&]:backdrop-blur-[16px]"
                initial={{ opacity: 0, scale: 0.92 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ duration: 0.55, ease: EXPO, delay: 0.06 }}
              >
                {TABS.map((id) => {
                  const p = PAGES[id];
                  const Icon = p.icon;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => go(id)}
                      aria-label={p.label}
                      aria-current={view === id ? "page" : undefined}
                      className="cb-dock-btn max-sm:!h-9 max-sm:!w-9"
                    >
                      <Icon size={17} aria-hidden="true" />
                      {id === "orders" && openCount > 0 && (
                        <span className="absolute right-px top-0.5 h-[17px] min-w-[17px] rounded-full bg-[var(--cb-coral)] px-[4px] text-center text-[10px] font-bold leading-[17px] text-[#14202a]">
                          {openCount}
                        </span>
                      )}
                      <span className="cb-tipr">{p.label}</span>
                    </button>
                  );
                })}
                <span className="mx-0.5 my-2 w-px bg-white/15 lg:mx-2.5 lg:my-1 lg:h-px lg:w-auto" aria-hidden="true" />
                <a href="/" className="cb-dock-btn max-sm:!h-9 max-sm:!w-9" aria-label="Lihat Toko Publik">
                  <Store size={17} aria-hidden="true" />
                  <span className="cb-tipr">Lihat Toko Publik</span>
                </a>
                <button
                  type="button"
                  onClick={() => setBell((b) => !b)}
                  aria-label="Notifikasi"
                  aria-expanded={bell}
                  className="cb-dock-btn max-sm:!h-9 max-sm:!w-9"
                >
                  <Bell size={17} aria-hidden="true" />
                  {unreadN > 0 && (
                    <span
                      className="absolute right-[9px] top-[8px] h-2 w-2 rounded-full bg-[var(--cb-down)] shadow-[0_0_0_2px_var(--cb-dock)]"
                      aria-hidden="true"
                    />
                  )}
                  <span className="cb-tipr">Notifikasi</span>
                </button>
                <button
                  type="button"
                  onClick={(e) => setThemeTo(theme === "dark" ? "light" : "dark", e.currentTarget)}
                  aria-label={theme === "dark" ? "Ubah ke mode terang" : "Ubah ke mode gelap"}
                  className="cb-dock-btn max-sm:!h-9 max-sm:!w-9"
                >
                  {theme === "dark" ? <Sun size={17} aria-hidden="true" /> : <Moon size={17} aria-hidden="true" />}
                  <span className="cb-tipr">{theme === "dark" ? "Mode Terang" : "Mode Gelap"}</span>
                </button>

                <AnimatePresence>
                  {bell && (
                    <div className="absolute bottom-[calc(100%+10px)] left-1/2 w-[min(360px,calc(100vw-24px))] -translate-x-1/2 lg:bottom-auto lg:left-[calc(100%+14px)] lg:top-1/2 lg:translate-x-0 lg:-translate-y-1/2">
                      <m.div
                        role="dialog"
                        aria-label="Notifikasi"
                        className="cb-float overflow-hidden rounded-[22px] text-[var(--cb-text)]"
                        initial={{ opacity: 0, scale: 0.95, y: 8 }}
                        animate={{ opacity: 1, scale: 1, y: 0 }}
                        exit={{ opacity: 0, scale: 0.97, y: 4, transition: { duration: 0.14 } }}
                        transition={{ duration: 0.3, ease: BACK }}
                      >
                        <div className="flex items-center justify-between border-b border-[var(--cb-line)] px-4 py-3.5">
                          <b className="text-sm font-bold">Aktivitas Terbaru</b>
                          <button
                            type="button"
                            className="text-[12.5px] font-semibold text-[var(--cb-primary-ink)] hover:underline"
                            onClick={() => setUnread(new Set())}
                          >
                            Tandai dibaca
                          </button>
                        </div>
                        <ul className="m-0 list-none p-0">
                          {data.notices.map((n) => {
                            const Icon = noticeIcon(n.kind);
                            const on = unread.has(n.id);
                            return (
                              <li
                                key={n.id}
                                className={`flex gap-[11px] border-b border-[var(--cb-line)] px-4 py-3 last:border-b-0 ${on ? "bg-[color-mix(in_srgb,var(--cb-primary-soft)_55%,transparent)]" : ""}`}
                              >
                                <span className="cb-well grid h-8 w-8 flex-none place-items-center rounded-full text-[var(--cb-primary)]">
                                  <Icon size={15} aria-hidden="true" />
                                </span>
                                <span className="min-w-0">
                                  <p className="text-[13px]">{n.text}</p>
                                  <small className="cb-faint text-xs">{n.meta}</small>
                                </span>
                              </li>
                            );
                          })}
                        </ul>
                      </m.div>
                    </div>
                  )}
                </AnimatePresence>
              </m.nav>
            </div>

            {/* Floating Elongated Pill Top Bar */}
            <m.header
              className="px-4 pt-3 pb-3 sm:px-6 lg:pl-[98px] lg:pr-7 lg:pt-4 lg:pb-4"
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, ease: EXPO }}
            >
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-full border border-[var(--cb-rim)] bg-gradient-to-b from-white via-[#FFFDF2] to-[#F4E06D]/85 px-3.5 py-1.5 text-[#19243A] shadow-[0_10px_28px_-14px_rgba(30,46,80,0.22)] backdrop-blur-md [.cb[data-theme=dark]_&]:bg-none [.cb[data-theme=dark]_&]:bg-[var(--cb-glass)] [.cb[data-theme=dark]_&]:text-[var(--cb-text)]">
                <button
                  type="button"
                  onClick={() => go("dashboard")}
                  className="inline-flex min-w-0 items-center gap-2.5 rounded-full py-0.5 pl-1 pr-2 text-left"
                >
                  <img
                    src="/static/images/logo-bem-ssmi.svg"
                    alt="Logo BEM SSMI"
                    className="h-8 w-8 flex-none object-contain drop-shadow-sm"
                  />
                  <span className="truncate text-[14px] font-bold tracking-[-0.02em]">
                    BEM SSMI
                  </span>
                </button>

                <div className="hidden min-w-0 lg:block">
                  <PillTabs<BemView>
                    label="Menu Admin"
                    items={tabItems}
                    value={view}
                    onSelect={go}
                  />
                </div>

                <div className="flex items-center gap-1.5">
                  <a href="/admin/kategori" className="cb-btn cb-btn-sm max-xl:hidden">
                    <Tag size={14} aria-hidden="true" /> Kategori
                  </a>
                  <a href="/admin/pelanggan" className="cb-btn cb-btn-sm max-xl:hidden">
                    <Users size={14} aria-hidden="true" /> Pelanggan ({data.counts.customers})
                  </a>
                  <button
                    type="button"
                    onClick={refreshData}
                    className="cb-btn cb-btn-sm"
                    aria-label="Segarkan data"
                  >
                    <RefreshCw size={14} className={refreshing ? "animate-spin" : ""} aria-hidden="true" />
                  </button>
                  <form action="/logout" method="POST" className="inline-flex">
                    <input type="hidden" name="csrf_token" value={getCsrfToken()} />
                    <button type="submit" className="cb-btn cb-btn-sm" aria-label="Keluar">
                      <LogOut size={14} aria-hidden="true" />
                    </button>
                  </form>
                  <span
                    className="grid h-9 w-9 place-items-center rounded-full bg-[var(--cb-glass-2)] p-0.5 shadow-[inset_0_0_0_1px_var(--cb-rim)]"
                    title={data.owner.name}
                  >
                    <Avatar name={data.owner.name} size={30} />
                  </span>
                </div>
              </div>

              {/* Mobile & Tablet Quick Navigation Strip for All Admin Tools */}
              <div className="cb-noscroll mt-2.5 flex items-center gap-1.5 overflow-x-auto pb-0.5 xl:hidden">
                <a href="/admin/kategori" className="cb-btn cb-btn-sm shrink-0">
                  <Tag size={13} aria-hidden="true" /> Kategori
                </a>
                <a href="/admin/pelanggan" className="cb-btn cb-btn-sm shrink-0">
                  <Users size={13} aria-hidden="true" /> Pelanggan ({data.counts.customers})
                </a>
                <a href="/admin/voucher" className="cb-btn cb-btn-sm shrink-0">
                  <Ticket size={13} aria-hidden="true" /> Voucher
                </a>
                <a href="/admin/doku-logs" className="cb-btn cb-btn-sm shrink-0">
                  <CreditCard size={13} aria-hidden="true" /> Log DOKU
                </a>
                <a href="/admin/pesanan" className="cb-btn cb-btn-sm shrink-0">
                  <ShoppingBag size={13} aria-hidden="true" /> Tabel Pesanan
                </a>
                <a href="/" className="cb-btn cb-btn-sm shrink-0">
                  <Store size={13} aria-hidden="true" /> Lihat Toko
                </a>
              </div>
            </m.header>

            {/* Main Content */}
            <main
              ref={mainRef}
              className="cb-scroll min-w-0 flex-1 px-4 pb-[110px] sm:px-6 lg:pb-12 lg:pl-[104px] lg:pr-7"
            >
              <div className="mb-5 flex min-h-12 flex-wrap items-center gap-x-6 gap-y-3 max-md:mb-4">
                <RiseTitle key={view} text={PAGES[view].label} />
                <div className="ml-auto inline-flex h-[34px] items-center gap-2 rounded-full bg-[var(--cb-mint)] pl-3 pr-3.5 text-[13px] font-semibold text-[var(--cb-text)] shadow-[inset_0_0_0_1px_var(--cb-line)] [.cb[data-palette=mono][data-theme=dark]_&]:bg-[var(--cb-glass-2)]">
                  <span className="cb-ping relative h-[7px] w-[7px] rounded-full bg-current" aria-hidden="true" />
                  <span>{data.counts.active_products} produk aktif</span>
                  <span className="opacity-50">·</span>
                  <span>{data.counts.total_orders} order</span>
                </div>
              </div>

              <AnimatePresence mode="wait" initial={false}>
                <m.div
                  key={view}
                  exit={{ opacity: 0, y: -6, transition: { duration: 0.16 } }}
                >
                  {view === "dashboard" && (
                    <DashboardView data={data} onGo={go} toast={toast} />
                  )}
                  {view === "orders" && (
                    <OrdersView orders={data.orders} onOpen={setOpenInvoice} />
                  )}
                  {view === "products" && (
                    <ProductsView products={data.products} onToggle={handleToggleProduct} />
                  )}
                  {view === "doku" && (
                    <DokuView
                      txs={data.doku_txs}
                      vouchers={data.vouchers}
                      dokuMode={data.store.doku_mode}
                      toast={toast}
                    />
                  )}
                  {view === "settings" && (
                    <SettingsView
                      theme={theme}
                      palette={palette}
                      onTheme={setThemeTo}
                      onPalette={setPalette}
                      store={data.store}
                      onSaveStore={handleSaveStore}
                    />
                  )}
                </m.div>
              </AnimatePresence>
            </main>
          </div>

          <OrderSheet
            order={data.orders.find((o) => o.invoice_number === openInvoice) ?? null}
            onClose={() => setOpenInvoice(null)}
            onSaveOrder={handleSaveOrder}
          />

          <div
            className="pointer-events-none fixed inset-x-3 bottom-[92px] z-[90] grid justify-items-center gap-2 lg:bottom-[18px]"
            role="status"
            aria-live="polite"
          >
            <AnimatePresence>
              {toasts.map((t) => (
                <m.div
                  key={t.id}
                  layout
                  className="pointer-events-auto flex max-w-[min(400px,calc(100vw-36px))] items-center gap-2.5 rounded-full bg-[var(--cb-pill)] py-2.5 pl-2.5 pr-4 text-[13.5px] font-semibold text-[var(--cb-on-pill)] shadow-[var(--cb-shadow-pop)]"
                  initial={{ opacity: 0, y: 16, scale: 0.96 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 8, scale: 0.98, transition: { duration: 0.18 } }}
                  transition={{ duration: 0.38, ease: BACK }}
                >
                  <span className="grid h-[26px] w-[26px] flex-none place-items-center rounded-full bg-[var(--cb-mint)] text-[#14202a]">
                    <Check size={14} strokeWidth={2.4} aria-hidden="true" />
                  </span>
                  {t.text}
                </m.div>
              ))}
            </AnimatePresence>
          </div>
        </div>
      </MotionConfig>
    </LazyMotion>
  );
}
