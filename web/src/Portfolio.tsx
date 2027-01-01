import { useState } from "react";
import {
  Layers,
  ShieldCheck,
  Boxes,
  CheckCircle,
  ScanSearch,
  Flag,
  HelpCircle,
  Users,
  Wallet,
  Shuffle,
} from "lucide-react";
import {
  Stats,
  Title,
  Select,
  Switch,
  Reset,
  Chart,
  Table,
  Note,
  Card,
  Tag,
  colors,
  states,
  blue,
  teal,
  amber,
  red,
  grey,
  num,
  money,
  pct,
  nice,
  tip,
  sum,
  line,
  axis,
} from "./ui";
type Band = {
  cat: string;
  first: number;
  last: number;
  size: number;
  sales: number;
  share: number;
  pareto: number;
  productivity: number;
  repeat: number | null;
  measured: number;
  protect: number;
};
type Scenario = [
  number,
  number,
  number,
  number,
  number,
  number,
  number[][],
  number | null,
  number | null,
];
type Pack = { cats: string[]; bands: Band[]; settings: Scenario[] };
const names = [
  "Receipt percentile",
  "Minimum buyers",
  "Weak repeat",
  "Switchers",
  "Loyal repeat",
];
const labels = [
  [35, 50, 65],
  [8, 10, 15],
  [15, 20, 25],
  [2, 3, 5],
  [35, 40, 50],
];
const start = [50, 10, 20, 3, 40];
const bandLabel = (b: Band) => nice(b.cat) + " · " + b.first + "–" + b.last;
export function Portfolio({
  data,
  category,
  setCategory,
  simulator,
}: {
  data: Pack;
  category: string;
  setCategory: (s: string) => void;
  simulator: boolean;
}) {
  const [params, Params] = useState(start),
    [state, State] = useState(""),
    [band, BandId] = useState("");
  const { cats, bands, settings } = data;
  const base = settings.find((r) => r[0] === 122)!;
  const active = simulator
    ? settings.find((r) => params.every((v, i) => r[i + 1] === v))!
    : base;
  const selected = cats
    .map((c, i) => ({ cat: c, n: active[6][i], old: base[6][i] }))
    .filter((x) => simulator || !category || x.cat === category);
  const counts = Array.from({ length: 6 }, (_, i) =>
      sum(selected, (r) => r.n[i]),
    ),
    before = states.map((_, i) => sum(selected, (r) => r.old[i]));
  const volume = sum(counts.slice(0, 5), (n) => n);
  const distribution = (
    <div className="distribution">
      {states.map((s, i) => (
        <button
          key={s}
          disabled={simulator}
          onClick={() => State(s === state ? "" : s)}
        >
          <Tag id={i} />
          <div className="tracks">
            <i
              style={{
                background: colors[i],
                width: (100 * counts[i]) / Math.max(...counts, ...before) + "%",
              }}
            />
            {simulator && (
              <i
                style={{
                  width:
                    (100 * before[i]) / Math.max(...counts, ...before) + "%",
                }}
              />
            )}
          </div>
          <strong>
            {num(counts[i])}
            {simulator && <small> / {num(before[i])}</small>}
          </strong>
        </button>
      ))}
    </div>
  );
  const groups = selected.map((x) => bands.filter((b) => b.cat === x.cat));
  const dots = groups.map((g) => g.filter((b) => b.repeat != null));
  const detail = bands.find((b) => band === bandLabel(b));
  const pick = (r: Band) => BandId(bandLabel(r) === band ? "" : bandLabel(r));
  const tipFor = (r: Band) =>
    tip(bandLabel(r), [
      ["Products", num(r.size)],
      ["Receipts", money(r.sales)],
      ["Cumulative share", pct(r.pareto)],
      ["Mean repeat", pct(r.repeat)],
    ]);
  const table = (
    <Table
      key={simulator ? "simulator" : state}
      label="category decisions"
      rows={selected}
      highlight={(r) => !!r.n[5]}
      cols={[
        ["Category", (r) => nice(r.cat)],
        ...states.flatMap(
          (s, i): [string, (r: (typeof selected)[number]) => number][] =>
            simulator || !state || s === state
              ? [[i === 4 ? "Sparse" : s, (r) => r.n[i]]]
              : [],
        ),
        [
          simulator ? "Changed" : "Products",
          (r) => (simulator ? r.n[5] : sum(r.n.slice(0, 5), (v) => v)),
        ],
      ]}
    />
  );
  if (simulator)
    return (
      <>
        <Title
          title="Decision Simulator"
          sub="Explore the full portfolio across 243 validated threshold combinations."
        >
          <Reset label="Reset defaults" click={() => Params(start)} />
        </Title>
        <div className="thresholds">
          {labels.map((choices, i) => (
            <section key={names[i]}>
              <h3>{names[i]}</h3>
              <Switch
                label={names[i]}
                labels={choices.map(
                  (v) => String(v) + ([2, 4].includes(i) ? "%" : ""),
                )}
                value={choices.indexOf(params[i])}
                set={(j) =>
                  Params(params.map((v, k) => (k === i ? choices[j] : v)))
                }
              />
            </section>
          ))}
        </div>
        <div className="scope" aria-live="polite">
          Scenario {active[0]} of {settings.length} ·{" "}
          {active === base ? "Default rules" : "Compared with default 122"}
          <span>Review + Candidate = Flagged</span>
        </div>
        <Stats
          items={[
            [
              "Flagged items",
              num(counts[2] + counts[3]),
              Flag,
              teal,
              "Default " + num(before[2] + before[3]),
            ],
            [
              "Historical exposure",
              money(active[8]),
              Wallet,
              teal,
              "Default " + money(base[8]),
            ],
            [
              "Unique households",
              num(active[7]),
              Users,
              blue,
              "Default " + num(base[7]),
            ],
            [
              "Candidates",
              num(counts[3]),
              ScanSearch,
              red,
              "Default " + num(before[3]),
            ],
            [
              "Changed decisions",
              num(counts[5]),
              Shuffle,
              amber,
              num(volume) + " evaluated",
            ],
          ]}
        />
        <div className="grid decisions">
          <Card
            title="Selected vs default"
            sub="Colored bars show the selection. Gray bars show the default."
          >
            {distribution}
          </Card>
          <Card
            title="Decisions by category"
            sub="Highlighted categories include changed recommendations."
          >
            {table}
            <Note>
              Historical receipts describe prior purchases. They cannot predict
              losses. Reach counts each household once. A dash withholds a total
              where comparing scenarios could isolate a small group.
            </Note>
          </Card>
        </div>
        <Note>
          These are screening rules. A candidate needs a review of availability
          and alternatives before a range decision. Individual product decisions
          stay in the private report.
        </Note>
      </>
    );
  return (
    <>
      <Title
        title="Assortment Intelligence"
        sub="Explore grouped receipt ranks and repeat demand within each category."
      >
        <Select
          icon={Layers}
          name="Assortment category"
          all="All categories"
          value={category}
          options={cats}
          set={(s) => {
            setCategory(s);
            BandId("");
            State("");
          }}
        />
        <Reset
          click={() => {
            setCategory("");
            BandId("");
            State("");
          }}
        />
      </Title>
      <Stats
        items={[
          ["Evaluated SKUs", num(volume), Boxes, teal],
          ["Protect", num(counts[0]), ShieldCheck, teal],
          ["Retain", num(counts[1]), CheckCircle, blue],
          ["Review", num(counts[2]), ScanSearch, amber],
          ["Candidate", num(counts[3]), Flag, red],
          ["Insufficient evidence", num(counts[4]), HelpCircle, grey],
        ]}
      />
      <div className="grid">
        <Card
          title="Receipt concentration"
          sub="Cumulative share through each rank band · 80% reference"
        >
          <div className="legend">
            {selected.map((r) => (
              <span key={r.cat}>
                <em style={{ color: colors[cats.indexOf(r.cat)] }} />
                {nice(r.cat)}
              </span>
            ))}
          </div>
          <Chart
            name="Pareto concentration"
            onPoint={(i, j) => pick(groups[j][i])}
            options={{
              grid: {
                top: 16,
                left: 6,
                bottom: 9,
                right: 15,
                containLabel: true,
              },
              xAxis: { ...axis, type: "value", min: 0 },
              yAxis: {
                ...axis,
                type: "value",
                max: 1,
                axisLabel: {
                  ...axis.axisLabel,
                  formatter: (v: number) => pct(v, 0),
                },
              },
              tooltip: {
                trigger: "item",
                formatter: (p: any) =>
                  tipFor(groups[p.seriesIndex][p.dataIndex]),
              },
              series: groups.map((g, i) => ({
                ...line(
                  g[0].cat,
                  g.map((b) => [b.last, b.pareto]),
                  colors[cats.indexOf(g[0].cat)],
                  false,
                ),
                markLine: i
                  ? undefined
                  : {
                      symbol: "none",
                      silent: true,
                      label: { show: false },
                      lineStyle: { color: grey },
                      data: [{ yAxis: 0.8 }],
                    },
              })),
            }}
          />
        </Card>
        <Card
          title="Productivity vs loyalty"
          sub="Mean receipt percentile (horizontal) and mean 56-day repeat (vertical)"
        >
          <Chart
            name="Mean repeat by band"
            onPoint={(i, j) => pick(dots[j][i])}
            options={{
              grid: {
                top: 16,
                left: 6,
                bottom: 8,
                right: 22,
                containLabel: true,
              },
              ...Object.fromEntries(
                ["xAxis", "yAxis"].map((s) => [
                  s,
                  {
                    ...axis,
                    type: "value",
                    min: 0,
                    max: s === "xAxis" ? 1 : undefined,
                    axisLabel: {
                      ...axis.axisLabel,
                      formatter: (v: number) => pct(v, 0),
                    },
                  },
                ]),
              ),
              tooltip: {
                trigger: "item",
                formatter: (p: any) => tipFor(dots[p.seriesIndex][p.dataIndex]),
              },
              series: dots.map((g, i) => ({
                type: "scatter",
                symbolSize: 12,
                data: g.map((r) => [r.productivity, r.repeat]),
                itemStyle: { color: colors[cats.indexOf(selected[i].cat)] },
              })),
            }}
          />
        </Card>
      </div>
      <Card
        title="Rank band scanner"
        sub="Select a chart point or a row. Each band combines at least 15 products."
      >
        {detail && (
          <Note>
            {bandLabel(detail)} · {num(detail.protect)} of {num(detail.size)}{" "}
            products protected. Mean repeat uses {num(detail.measured)} products
            with eligible buyers.{" "}
            <button className="link" onClick={() => BandId("")}>
              Clear selection
            </button>
          </Note>
        )}
        <Table
          key={category + band}
          label="rank bands"
          search={band ? undefined : bandLabel}
          rows={detail ? [detail] : groups.flat()}
          action={pick}
          sort={2}
          desc
          cols={[
            ["Category and ranks", bandLabel],
            ["Products", (r) => r.size],
            ["Receipts", (r) => r.sales, (r) => money(r.sales)],
            ["Category share", (r) => r.share, (r) => pct(r.share)],
            ["Mean repeat", (r) => r.repeat, (r) => pct(r.repeat)],
            ["Protected", (r) => r.protect],
          ]}
        />
      </Card>
      <div className="grid decisions">
        <Card
          title="Recommendation distribution"
          sub="Select a decision to focus the category table."
        >
          {distribution}
        </Card>
        <Card
          title={state || "Default decisions"}
          sub="Category totals at the default thresholds"
        >
          {table}
          <Note>
            Repeat is an unweighted mean of defined product rates. Individual
            rankings and substitute links are withheld. Low receipts alone do
            not justify removing a product.
          </Note>
        </Card>
      </div>
    </>
  );
}
