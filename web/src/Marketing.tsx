import { useState } from "react";
import {
  Layers,
  CalendarDays,
  Ticket,
  Activity,
  TrendingUp,
  Clock,
  Users,
  ArrowRightLeft,
  Wallet,
  Mail,
  Repeat,
  Percent,
  Tags,
} from "lucide-react";
import {
  Stats,
  Title,
  Select,
  Reset,
  Chart,
  Table,
  Bars,
  Note,
  Blank,
  Card,
  Interval,
  blue,
  teal,
  amber,
  red,
  grey,
  num,
  money,
  pct,
  nice,
  rate,
  tip,
  sum,
  plot,
  line,
  unique,
  short,
  axis,
} from "./ui";
type Group = {
  scope: string;
  label: string;
  count: number;
  shifts: number;
  series: number[];
  baseline: number;
  post_gap: number;
  net: number;
};
type Promo = {
  groups: Group[];
  stages: [string, number, number, number, number][];
  intervals: {
    Category: string;
    Channel: string;
    estimated: number;
    stores: number;
    uplift: number;
    store_lo: number | null;
    store_hi: number | null;
  }[];
  tests: {
    Category: string;
    Screen: string;
    Method: string;
    events: number;
    ratio_gap: number | null;
  }[];
};
function scale(rows: (number | null)[][]) {
  return Math.max(0.01, ...rows.flat().map((x) => Math.abs(x ?? 0)));
}
const placement = (m: string) => (m === "both" ? "Display + mailer" : nice(m));
const screens: Record<string, string> = {
  low_variation: "Low variation",
  partial_or_better: "Partial or better",
  drop_leading_sku: "Exclude top SKU",
  complete: "Complete histories",
  early: "Early weeks",
  late: "Later weeks",
};
export function Promotions({ data }: { data: Promo }) {
  const [cat, C] = useState(""),
    [place, P] = useState(""),
    [method, M] = useState("");
  const inCat = (e: { Category: string }) => !cat || cat === e.Category;
  const pool = data.groups.filter((e) => e.scope === "Category");
  const sources = data.groups.filter((e) => e.scope === "Mechanism");
  const chosen = place
    ? sources.filter((r) => r.label === place)
    : pool.filter((r) => !cat || r.label === cat);
  const stages = [1, 2, 3, 4].map((i) =>
    sum(
      data.stages.filter((r) => !cat || r[0] === cat),
      (r) => Number(r[i]),
    ),
  );
  const gap = (r: Group) => r.series[4] - r.baseline;
  const fixed = sum(chosen, (e) => e.baseline),
    now = sum(chosen, gap),
    later = sum(chosen, (e) => e.post_gap),
    net = sum(chosen, (e) => e.net),
    slots = Array.from({ length: 9 }, (_, i) => i - 4);
  const measures = slots.map((_, i) => sum(chosen, (e) => e.series[i]));
  const rates = data.intervals.filter(inCat),
    limit = scale(rates.map((r) => [r.uplift, r.store_lo, r.store_hi]));
  const scoped = data.tests.filter(
    (r) => inCat(r) && (!method || r.Method === method),
  );
  const amount = (x: number) => (chosen.length ? money(x) : "—");
  const curve = plot(
    slots.map(String),
    [
      line("Observed receipts", measures),
      {
        ...line(
          "Historical baseline",
          slots.map(() => fixed),
          blue,
          false,
        ),
        showSymbol: false,
        lineStyle: { type: "dashed" },
        markLine: {
          symbol: "none",
          silent: true,
          lineStyle: { color: grey },
          label: { show: false },
          data: [{ xAxis: 4 }],
        },
      },
    ],
    (n) => "$" + short(n),
  );
  const bridge = [
    [0, now],
    [now, net],
    [0, net],
  ];
  const names = ["Week 0", "Weeks 1–4", "Net gap"];
  return (
    <>
      <Title
        title="Promotion Intelligence"
        sub="Compare the event week and the four weeks that follow."
      >
        <Select
          name="Promotion category"
          icon={Layers}
          value={cat}
          set={(v) => {
            C(v);
            P("");
          }}
          all="All categories"
          options={unique(pool.map((e) => e.label))}
        />
        <Select
          name="Placement"
          value={place}
          set={(v) => {
            P(v);
            C("");
          }}
          options={unique(sources.map((e) => e.label)).map((m) => [
            m,
            placement(m),
          ])}
          all="All placements"
        />

        <Reset
          click={() => {
            C("");
            P("");
            M("");
          }}
        />
      </Title>
      <Stats
        items={[
          ["Category runs", num(stages[0]), Tags, blue],
          [
            "Complete events",
            num(sum(chosen, (r) => r.count)),
            CalendarDays,
            teal,
          ],
          ["Week 0 gap", amount(now), TrendingUp, teal],
          ["Next four weeks", amount(later), Clock, blue],
          ["Net gap", amount(net), Wallet, amber],
          [
            "Possible shifts",
            num(sum(chosen, (r) => r.shifts)),
            ArrowRightLeft,
            red,
          ],
        ]}
      />
      <div className="grid wide">
        <Card
          title="Promotion Autopsy"
          sub={
            "Weeks relative to placement · " +
            num(sum(chosen, (r) => r.count)) +
            " complete events"
          }
        >
          <div className="legend">
            <span>
              <em style={{ color: teal }} />
              Observed receipts
            </span>
            <span>
              <em style={{ color: blue }} />
              Historical baseline
            </span>
          </div>
          {chosen.length ? (
            <Chart
              name="Promotion Autopsy"
              steps={9}
              options={{
                ...curve,
                tooltip: {
                  formatter: (p: any) => {
                    const i = p[0].dataIndex;
                    return tip("Offset " + slots[i], [
                      ["Observed", money(measures[i])],
                      ["Baseline", money(fixed)],
                      ["Gap", money(measures[i] - fixed)],
                    ]);
                  },
                },
              }}
            />
          ) : (
            <Blank />
          )}
        </Card>
        <Card
          title="Receipt gap waterfall"
          sub="Event plus subsequent gap · USD"
        >
          {chosen.length ? (
            <Chart
              name="Receipt gap waterfall"
              height={276}
              options={{
                grid: {
                  top: 36,
                  bottom: 32,
                  left: 6,
                  right: 14,
                  containLabel: true,
                },
                xAxis: {
                  ...axis,
                  type: "category",
                  data: names,
                  splitLine: { show: false },
                },
                yAxis: { ...axis, type: "value", scale: true },
                tooltip: {
                  formatter: (p: any) =>
                    tip(names[p[0].dataIndex], [
                      ["Gap", money([now, later, net][p[0].dataIndex])],
                    ]),
                },
                series: [
                  {
                    type: "custom",
                    data: bridge.map(([a, b], i) => [i, a, b]),
                    encode: { x: 0, y: [1, 2] },
                    renderItem: (p: any, api: any) => {
                      const i = api.value(0),
                        [x, y] = api.coord([i, api.value(1)]),
                        end = api.coord([i, api.value(2)])[1],
                        w = api.size([1, 0])[0] * 0.57;
                      return {
                        type: "group",
                        children: [
                          {
                            type: "rect",
                            shape: {
                              x: x - w / 2,
                              y: Math.min(y, end),
                              width: w,
                              height: Math.max(Math.abs(y - end), 1),
                            },
                            style: {
                              fill: i === 2 ? blue : end <= y ? teal : red,
                            },
                          },
                          ...(i < 2
                            ? [
                                {
                                  type: "line",
                                  shape: {
                                    x1: x + w / 2,
                                    y1: end,
                                    x2: x + w * 1.26,
                                    y2: end,
                                  },
                                  style: { stroke: grey, lineDash: [3, 2] },
                                },
                              ]
                            : []),
                          {
                            type: "text",
                            style: {
                              text: money([now, later, net][i]),
                              x,
                              y: Math.min(y, end) - 16,
                              align: "center",
                              fill: "#f1f5f9",
                              fontSize: 11,
                            },
                          },
                        ],
                      };
                    },
                  },
                ],
              }}
            />
          ) : (
            <Blank />
          )}
        </Card>
      </div>
      <Note>
        These historical differences depend on the baseline. Post-event declines
        can suggest timing shifts. They cannot establish incremental sales or
        substitution.
      </Note>
      <div className="grid wide">
        <Card
          title="Promotion groups"
          sub="Select a row. Category and placement are separate views of the same events."
        >
          <Table
            label="promotion groups"
            rows={data.groups}
            action={(r) => {
              C(r.scope === "Category" ? r.label : "");
              P(r.scope === "Mechanism" ? r.label : "");
            }}
            highlight={(r) => r.label === cat || r.label === place}
            cols={[
              [
                "Group",
                (r) => r.label,
                (r) =>
                  r.scope === "Category" ? nice(r.label) : placement(r.label),
              ],
              [
                "Scope",
                (r) => r.scope,
                (r) => (r.scope === "Category" ? "Category" : "Placement"),
              ],
              ["Events", (r) => r.count],
              ["Week 0", gap, (r) => money(gap(r))],
              ["Subsequent", (r) => r.post_gap, (r) => money(r.post_gap)],
              ["Net", (r) => r.net, (r) => money(r.net)],
            ]}
          />
          <Note>
            Choose one grouping at a time. Crossed selections and individual
            event histories stay private. Qualification and evidence tables
            retain category scope.
          </Note>
        </Card>
        <Card title="Qualification" sub="Category scope · All placement types">
          <Bars
            rows={stages.map((v, i) => [
              [
                "Support runs",
                "With purchases",
                "Partial or better",
                "Complete",
              ][i],
              Math.sqrt(v),
              Math.sqrt(stages[0]),
              num(v),
              i === 3 ? teal : blue,
            ])}
          />
          <Note>
            Bar lengths use a square-root scale to keep small stages visible.
            Only complete histories enter the autopsy.
          </Note>
        </Card>
      </div>
      <Card
        title="Immediate gap by placement"
        sub="Category scope · 95% store bootstrap intervals around zero. Only groups with at least 10 stores, 10 events and available bounds are shown."
      >
        <Table
          label="placement intervals"
          rows={rates}
          cols={[
            [
              "Channel",
              (r) => r.Channel,
              (r) => nice(r.Channel.replace("both", "display + mailer")),
            ],
            ["Events", (r) => r.estimated],
            ["Stores", (r) => r.stores],
            [
              "95% interval",
              (r) => r.uplift,
              (r) => (
                <Interval
                  value={r.uplift}
                  low={r.store_lo}
                  high={r.store_hi}
                  max={limit}
                />
              ),
            ],
            ["Gap", (r) => r.uplift, (r) => pct(r.uplift)],
            ["Lower", (r) => r.store_lo, (r) => pct(r.store_lo)],
            ["Upper", (r) => r.store_hi, (r) => pct(r.store_hi)],
          ]}
        />
      </Card>
      <Card
        title="Baseline sensitivity"
        sub="Category scope · Screens with at least 10 observations and an available estimate."
        action={
          <Select
            name="Baseline method"
            value={method}
            all="All baselines"
            set={M}
            options={unique(data.tests.map((r) => r.Method))}
          />
        }
      >
        <Table
          key={cat + method}
          label="sensitivity"
          rows={scoped}
          cols={[
            ["Category", (r) => r.Category, (r) => nice(r.Category)],
            ["Baseline", (r) => r.Method, (r) => nice(r.Method)],
            [
              "Screen",
              (r) => r.Screen,
              (r) => screens[r.Screen] ?? nice(r.Screen),
            ],
            ["Sample", (r) => r.events],
            ["Receipt gap", (r) => r.ratio_gap, (r) => pct(r.ratio_gap)],
          ]}
        />
      </Card>
    </>
  );
}
type Offer = {
  Type: string;
  Campaign: number;
  recipients: number;
  redeeming: number;
  redemptions: number;
  overlap: number;
  eligible: number;
  available_controls: number;
  pairs: number;
  retention: number;
  max_after: number | null;
  diagnostic_gap: number | null;
  diagnostic_low: number | null;
  diagnostic_high: number | null;
};
const diagnosis = (r: Offer) =>
  r.pairs < 30
    ? "Few pairs"
    : r.max_after == null
      ? "Unavailable"
      : r.max_after > 0.1
        ? "Imbalance"
        : r.retention < 0.5
          ? "Low retention"
          : "Review trends";
export function Campaigns({
  rows: data,
}: {
  rows: {
    totals: Pick<
      Offer,
      "Type" | "recipients" | "redeeming" | "redemptions" | "overlap"
    >[];
    matched: Offer[];
  };
}) {
  const { totals, matched: rows } = data;
  const [kind, K] = useState(""),
    [id, I] = useState("");
  const types = unique(totals.map((r) => r.Type)),
    pool = rows.filter((r) => !kind || r.Type === kind);
  const list = pool.filter((r) => !id || String(r.Campaign) === id),
    headerRows = [
      ...(id ? list : totals.filter((r) => !kind || r.Type === kind)),
    ],
    n = sum(headerRows, (r) => r.recipients),
    redeemed = sum(headerRows, (r) => r.redeeming);
  const show = (r: Offer) => {
    K(r.Type);
    I(String(r.Campaign));
  };
  const spot = id ? list[0] : rows.find((r) => r.Campaign === 18)!;
  const limit = scale(
    list.map((r) => [r.diagnostic_low, r.diagnostic_high, r.diagnostic_gap]),
  );
  return (
    <>
      <Title
        title="Campaign Intelligence"
        sub="KPIs include all assignments in scope. Only qualifying campaign summaries are selectable."
      >
        <Select
          name="Campaign type"
          all="All types"
          value={kind}
          set={(s) => {
            K(s);
            I("");
          }}
          options={types}
        />
        <Select
          name="Campaign number"
          all="All campaigns"
          value={id}
          set={I}
          options={pool.map((r) => [
            String(r.Campaign),
            "Campaign " + r.Campaign,
          ])}
        />
        <Reset
          click={() => {
            I("");
            K("");
          }}
        />
      </Title>
      <Stats
        items={[
          ["Assignments", num(n), Mail, blue],
          ["Redeeming pairs", num(redeemed), Users, teal],
          ["Participation", pct(rate(redeemed, n)), Percent, teal],
          [
            "Coupon uses",
            num(sum(headerRows, (r) => r.redemptions)),
            Ticket,
            amber,
          ],
          [
            "Overlapping assignments",
            num(sum(headerRows, (r) => r.overlap)),
            Repeat,
            red,
          ],
        ]}
      />
      <div className="grid">
        <Card
          title="Participation by type"
          sub="Redeeming pairs divided by assignments · Select a type"
        >
          <Bars
            rows={types.map((t) => {
              const r = totals.filter((x) => x.Type === t),
                v =
                  rate(
                    sum(r, (a) => a.redeeming),
                    sum(r, (a) => a.recipients),
                  ) ?? 0;
              return [
                nice(t),
                v,
                1,
                pct(v),
                kind === t ? teal : blue,
                () => {
                  K(t === kind ? "" : t);
                  I("");
                },
              ];
            })}
          />
          <p>
            All campaign types are shown for comparison. The same household can
            receive several assignments.
          </p>
        </Card>
        <Card
          title={"Campaign " + spot.Campaign + " spotlight"}
          sub={
            id
              ? "Selected campaign · Same-store matching"
              : "Reference case · Independent of filters"
          }
          action={
            <button className="reset" onClick={() => (id ? I("") : show(spot))}>
              {id ? "Clear campaign" : "Inspect campaign 18"}
            </button>
          }
        >
          <div className="spot">
            <div>
              <small>Weekly gap</small>
              <strong>{money(spot.diagnostic_gap)}</strong>
            </div>
            <div>
              <small>Matched pairs</small>
              <strong>{num(spot.pairs)}</strong>
            </div>
            <div>
              <small>Retention</small>
              <strong>{pct(spot.retention)}</strong>
            </div>
          </div>
          <Note>
            {diagnosis(spot)} · {spot.eligible} eligible recipients and{" "}
            {spot.available_controls} available controls.{" "}
            {spot.diagnostic_low != null
              ? "Conditional 95% interval from " +
                money(spot.diagnostic_low) +
                " to " +
                money(spot.diagnostic_high) +
                "."
              : "Interval unavailable."}
          </Note>
        </Card>
      </div>
      <Card
        title="Matched weekly change"
        sub="Conditional 95% intervals · The center tick represents zero. Select a campaign for its diagnostics."
      >
        <Table
          key={kind + id}
          label="matching"
          rows={list}
          action={show}
          sort={2}
          desc
          cols={[
            ["Campaign", (r) => r.Campaign],
            [
              "95% interval",
              (r) => r.diagnostic_gap,
              (r) => (
                <Interval
                  value={r.diagnostic_gap}
                  low={r.diagnostic_low}
                  high={r.diagnostic_high}
                  max={limit}
                />
              ),
            ],
            [
              "Weekly gap",
              (r) => r.diagnostic_gap,
              (r) => money(r.diagnostic_gap),
            ],
            ["Low", (r) => r.diagnostic_low, (r) => money(r.diagnostic_low)],
            ["High", (r) => r.diagnostic_high, (r) => money(r.diagnostic_high)],
            ["Eligible", (r) => r.eligible],
            ["Pairs", (r) => r.pairs],
            ["Retained", (r) => r.retention, (r) => pct(r.retention)],
            [
              "Max SMD",
              (r) => r.max_after,
              (r) => r.max_after?.toFixed(3) ?? "—",
            ],
            ["Evidence", diagnosis],
          ]}
        />
        <Note>
          Fewer than 30 pairs suppresses the interval. Retention below 50% or
          maximum standardized mean difference above 0.10 weakens comparability.
          These exploratory gaps do not establish campaign lift.
        </Note>
      </Card>
      <Card
        title="Campaign participation"
        sub="Displayed campaigns have at least 50 assignments, 10 redeeming pairs and 30 matched pairs. Type totals include all campaigns."
      >
        <Table
          key={kind + id}
          label="campaigns"
          rows={list}
          action={show}
          sort={2}
          desc
          cols={[
            ["Campaign", (r) => r.Campaign],
            ["Type", (r) => nice(r.Type)],
            ["Assigned", (r) => r.recipients, (r) => num(r.recipients)],
            ["Redeeming pairs", (r) => r.redeeming],
            ["Coupon uses", (r) => r.redemptions],
            [
              "Participation",
              (r) => rate(r.redeeming, r.recipients),
              (r) => pct(rate(r.redeeming, r.recipients)),
            ],
            ["Overlaps", (r) => r.overlap],
          ]}
        />
      </Card>
    </>
  );
}
