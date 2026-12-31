import { useState, useEffect, useRef, type ReactNode } from "react";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Info,
  RotateCcw,
  Search,
  X,
  type LucideIcon,
} from "lucide-react";
import * as ec from "echarts/core";
import {
  CustomChart,
  LineChart,
  ScatterChart,
  BarChart,
  PieChart,
} from "echarts/charts";
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  MarkLineComponent,
  MarkAreaComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
ec.use([
  CanvasRenderer,
  CustomChart,
  LineChart,
  ScatterChart,
  BarChart,
  PieChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  MarkLineComponent,
  MarkAreaComponent,
]);
export const colors = ["#54D6C7", "#7B9CF5", "#E9B65D", "#E57373", "#94A3B8"],
  [teal, blue, amber, red, grey] = colors;
export const states = [
  "Protect",
  "Retain",
  "Review",
  "Candidate",
  "Insufficient evidence",
];
const usd = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
  }),
  count = new Intl.NumberFormat("en-US");
export const money = (v?: number | null) => (v == null ? "—" : usd.format(v)),
  num = (v?: number | null) => (v == null ? "—" : count.format(v)),
  pct = (v?: number | null, d = 1) =>
    v == null ? "—" : (v * 100).toFixed(d) + "%",
  rate = (v: number, n: number) => (n ? v / n : null);
export const short = (n: number) =>
  Math.abs(n) >= 1e6
    ? +(n / 1e6).toFixed(1) + "M"
    : Math.abs(n) >= 1000
      ? +(n / 1000).toFixed(1) + "k"
      : num(n);
export const nice = (s: string) =>
  s
    .toLowerCase()
    .replace(/\b\w/g, (m) => m.toUpperCase())
    .replace("Typea", "Type A")
    .replace("Typeb", "Type B")
    .replace("Typec", "Type C");
export function sum<T>(rows: T[], get: (r: T) => number) {
  return rows.reduce((a, b) => a + get(b), 0);
}
export function unique<T>(a: T[]) {
  return [...new Set(a)].sort();
}
export const esc = (s: string) =>
  s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
export function tip(title: string, pairs: [string, string][]) {
  return (
    "<b>" +
    esc(title) +
    "</b>" +
    pairs
      .map(
        ([key, val]) =>
          '<div class="tiprow"><span>' +
          esc(key) +
          "</span><strong>" +
          esc(val) +
          "</strong></div>",
      )
      .join("")
  );
}
export function Select({
  name,
  value,
  all,
  options,
  set,
  icon: Icon,
}: {
  name: string;
  value: string;
  all?: string;
  options: (string | [string, string])[];
  set: (s: string) => void;
  icon?: LucideIcon;
}) {
  return (
    <label className="select">
      {Icon && <Icon size={16} />}
      <select
        aria-label={name}
        value={value}
        onChange={(e) => set(e.currentTarget.value)}
      >
        {all && <option value="">{all}</option>}
        {options.map((o) => {
          const [k, v] = typeof o === "string" ? [o, nice(o)] : o;
          return (
            <option key={k} value={k}>
              {v}
            </option>
          );
        })}
      </select>
      <ChevronDown size={15} />
    </label>
  );
}
export function Reset({
  click,
  label = "Reset",
}: {
  click: () => void;
  label?: string;
}) {
  return (
    <button className="reset" onClick={click}>
      <RotateCcw size={15} />
      {label}
    </button>
  );
}
export function Title({
  title,
  sub,
  children,
}: {
  title: string;
  sub: string;
  children: ReactNode;
}) {
  return (
    <section className="heading">
      <div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      <div className="filters">{children}</div>
    </section>
  );
}
export function Card({
  title,
  sub,
  action,
  children,
  cls = "",
}: {
  title: string;
  sub?: string;
  action?: ReactNode;
  children: ReactNode;
  cls?: string;
}) {
  return (
    <section className={"card " + cls}>
      <header>
        <div>
          <h2>{title}</h2>
          {sub && <p>{sub}</p>}
        </div>
        {action}
      </header>
      {children}
    </section>
  );
}
export function Note({ children }: { children: ReactNode }) {
  return (
    <aside>
      <Info size={16} />
      <div>{children}</div>
    </aside>
  );
}
export function Switch({
  labels,
  value,
  set,
  label,
}: {
  labels: string[];
  value: number;
  set: (v: number) => void;
  label: string;
}) {
  return (
    <div role="group" className="switch" aria-label={label}>
      {labels.map((s, i) => (
        <button key={s} aria-pressed={value === i} onClick={() => set(i)}>
          {s}
        </button>
      ))}
    </div>
  );
}
export function Stats({
  items,
}: {
  items: [string, string, LucideIcon, string, string?][];
}) {
  return (
    <div className={"stats n" + items.length}>
      {items.map(([title, v, Icon, accent, hint]) => (
        <div
          key={title}
          className="stat"
          style={{ "--tint": accent } as React.CSSProperties}
        >
          <div>
            <i>
              <Icon size={17} />
            </i>
            {title}
          </div>
          <strong>{v}</strong>
          {hint && <small>{hint}</small>}
        </div>
      ))}
    </div>
  );
}
export function Tag({ id }: { id: number }) {
  return (
    <span className="tag" style={{ color: colors[id] }}>
      <em />
      {states[id]}
    </span>
  );
}
export function Blank({
  children = "No observations for this selection.",
}: {
  children?: ReactNode;
}) {
  return <div className="blank">{children}</div>;
}
export const axis = {
  axisLine: { show: false },
  axisTick: { show: false },
  axisLabel: { color: "#adc0d8", fontSize: 11, hideOverlap: true },
  splitLine: { show: true, lineStyle: { color: "#293c56", type: "dashed" } },
};
export function line(name: string, data: any[], color = teal, area = true) {
  return {
    type: "line",
    name,
    data,
    showSymbol: data.filter((x) => x != null).length < 14,
    symbol: "circle",
    symbolSize: 6,
    lineStyle: { width: 2.6 },
    itemStyle: { color },
    areaStyle: area
      ? {
          color: new ec.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: color + "60" },
            { offset: 1, color: color + "01" },
          ]),
        }
      : undefined,
  };
}
export function plot(
  labels: (string | number)[],
  series: any[],
  format: (n: number) => string = short,
) {
  return {
    grid: { left: 6, right: 15, top: 23, bottom: 10, containLabel: true },
    xAxis: {
      ...axis,
      type: "category",
      boundaryGap: false,
      data: labels,
      splitLine: { show: false },
      axisLabel: { ...axis.axisLabel, margin: 14, showMaxLabel: true },
    },
    yAxis: {
      ...axis,
      type: "value",
      axisLabel: { ...axis.axisLabel, formatter: format },
    },
    series,
  };
}
export function Chart({
  name,
  options,
  height = 252,
  onPoint,
  steps = 0,
}: {
  name: string;
  options: any;
  height?: number;
  onPoint?: (i: number, s: number) => void;
  steps?: number;
}) {
  const el = useRef<HTMLDivElement>(null),
    inst = useRef<ec.ECharts | null>(null),
    pos = useRef(0);
  useEffect(() => {
    const dom = el.current!,
      chart = ec.init(dom);
    inst.current = chart;
    const observer = new ResizeObserver(() => {
      if (dom.clientWidth) chart.resize();
    });
    observer.observe(dom);
    return () => {
      observer.disconnect();
      chart.dispose();
    };
  }, []);
  useEffect(() => {
    const chart = inst.current!;
    pos.current = 0;
    chart.setOption(
      {
        animation: false,
        textStyle: { fontFamily: "Segoe UI, sans-serif" },
        color: colors,
        ...options,
        tooltip: {
          trigger: "axis",
          confine: true,
          transitionDuration: 0,
          backgroundColor: "#0b1526",
          borderColor: "#405b78",
          padding: 14,
          textStyle: { fontSize: 13, color: "#f1f5f9" },
          axisPointer: { lineStyle: { color: grey } },
          ...options.tooltip,
        },
      },
      true,
    );
    chart.off("click");
    chart.on("click", (p: any) => {
      if (p.componentType === "series") onPoint?.(p.dataIndex, p.seriesIndex);
    });
  }, [options, onPoint]);
  return (
    <div
      ref={el}
      className="chart"
      style={{ height }}
      role="img"
      aria-label={
        name + (steps ? " · Use left and right arrows for details" : "")
      }
      tabIndex={steps ? 0 : undefined}
      onBlur={() => inst.current?.dispatchAction({ type: "hideTip" })}
      onKeyDown={(e) => {
        if (!steps) return;
        if (e.key === "Escape") {
          inst.current?.dispatchAction({ type: "hideTip" });
          return;
        }
        if (e.key === "Enter") {
          onPoint?.(pos.current, 0);
          return;
        }
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
        e.preventDefault();
        pos.current =
          e.key === "Home"
            ? 0
            : e.key === "End"
              ? steps - 1
              : Math.min(
                  steps - 1,
                  Math.max(0, pos.current + (e.key === "ArrowLeft" ? -1 : 1)),
                );
        inst.current?.dispatchAction({
          type: "showTip",
          seriesIndex: 0,
          dataIndex: pos.current,
        });
      }}
    />
  );
}
export type Column<T> = [
  string,
  (r: T) => number | string | null,
  ((r: T) => ReactNode)?,
];
export function Table<T>({
  label,
  rows,
  cols,
  search,
  action,
  sort = 0,
  desc = false,
  limit = 8,
  highlight,
}: {
  label: string;
  rows: T[];
  cols: Column<T>[];
  search?: (r: T) => string;
  action?: (r: T) => void;
  sort?: number;
  desc?: boolean;
  limit?: number;
  highlight?: (r: T) => boolean;
}) {
  const [q, Q] = useState(""),
    [idx, I] = useState(sort),
    [reverse, R] = useState(desc),
    [page, P] = useState(0);
  const list = search
    ? rows.filter((r) =>
        search(r).toLowerCase().includes(q.toLowerCase().trim()),
      )
    : [...rows];
  const pick = cols[idx][1];
  list.sort((a, b) => {
    const x = pick(a),
      y = pick(b);
    if (x == null || y == null) return x == null ? Number(y != null) : -1;
    return (
      (reverse ? -1 : 1) *
      (typeof x === "number" && typeof y === "number"
        ? x - y
        : String(x).localeCompare(String(y), "en", { numeric: true }))
    );
  });
  const max = Math.max(0, Math.ceil(list.length / limit) - 1),
    n = Math.min(max, page);
  const container = useRef<HTMLDivElement>(null),
    [pan, Pan] = useState(false);
  useEffect(() => {
    const box = container.current!;
    const obs = new ResizeObserver(() =>
      Pan(box.scrollWidth > box.clientWidth + 3),
    );
    obs.observe(box);
    obs.observe(box.querySelector("table")!);
    return () => obs.disconnect();
  }, []);
  return (
    <>
      {search && (
        <div className="search">
          <Search size={16} />
          <input
            type="search"
            placeholder={"Search " + label}
            aria-label={"Search " + label}
            value={q}
            onChange={(e) => {
              Q(e.target.value);
              P(0);
            }}
          />
          <small>{num(list.length)} results</small>
        </div>
      )}
      <div
        ref={container}
        className="tablebox"
        tabIndex={0}
        role="region"
        aria-label={label}
      >
        <table>
          <thead>
            <tr>
              {cols.map(([title], i) => {
                const Icon =
                  idx !== i ? ArrowUpDown : reverse ? ArrowDown : ArrowUp;
                return (
                  <th
                    key={title}
                    aria-sort={
                      idx === i
                        ? reverse
                          ? "descending"
                          : "ascending"
                        : "none"
                    }
                  >
                    <button
                      onClick={() => {
                        R(idx === i ? !reverse : false);
                        I(i);
                        P(0);
                      }}
                    >
                      {title}
                      <Icon size={12} />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {list.slice(n * limit, n * limit + limit).map((r, j) => (
              <tr
                key={j}
                className={highlight?.(r) ? "changed" : ""}
                onClick={() => action?.(r)}
                data-link={!!action}
              >
                {cols.map(([t, get, render], i) => {
                  const v = render ? render(r) : (get(r) ?? "—");
                  return (
                    <td key={t}>
                      {i === 0 && action ? (
                        <button className="link">
                          {v}
                          <ChevronRight size={13} />
                        </button>
                      ) : (
                        v
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <small hidden={!pan} className="panHint">
        Scroll sideways for more columns →
      </small>
      {!list.length && <Blank />}
      {max > 0 && (
        <div className="pager">
          <small>
            {n * limit + 1}–{Math.min((n + 1) * limit, list.length)} of{" "}
            {num(list.length)}
          </small>
          <button
            aria-label="Previous page"
            disabled={!n}
            onClick={() => P(n - 1)}
          >
            <ChevronLeft size={16} />
          </button>
          <button
            aria-label="Next page"
            disabled={n === max}
            onClick={() => P(n + 1)}
          >
            <ChevronRight size={16} />
          </button>
        </div>
      )}
    </>
  );
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const d = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const node = d.current!;
    node.showModal();
    return () => node.close();
  }, []);
  return (
    <dialog
      aria-label={title}
      ref={d}
      onCancel={close}
      onClick={(e) => {
        if (e.target === d.current) close();
      }}
    >
      <article>
        <header>
          <h2>{title}</h2>
          <button aria-label="Close" onClick={close}>
            <X size={20} />
          </button>
        </header>
        {children}
      </article>
    </dialog>
  );
}
export function Bars({
  rows,
}: {
  rows: [string, number, number, string, string, (() => void)?][];
}) {
  return (
    <div className="bars">
      {rows.map(([title, v, max, text, color, click]) => (
        <button
          key={title}
          disabled={!click}
          onClick={click}
          title={title + " · " + text}
        >
          <span>{title}</span>
          <div>
            <i
              style={{
                width: Math.min(100, max ? (v / max) * 100 : 0) + "%",
                background: color,
              }}
            />
          </div>
          <strong>{text}</strong>
        </button>
      ))}
    </div>
  );
}
export function Interval({
  low,
  high,
  value,
  max,
}: {
  low: number | null;
  high: number | null;
  value: number | null;
  max: number;
}) {
  const x = (v: number) => 50 + (48 * v) / max + "%";
  return value == null ? (
    "—"
  ) : (
    <div className="range">
      {low != null && high != null && (
        <i style={{ left: x(low), width: (48 * (high - low)) / max + "%" }} />
      )}
      <em style={{ left: x(value) }} />
    </div>
  );
}
