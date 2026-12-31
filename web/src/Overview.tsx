import { useState } from "react";
import {
  Wallet,
  ShoppingBasket,
  Users,
  ReceiptText,
  Store,
  BadgePercent,
  Layers,
  CalendarDays,
} from "lucide-react";
import {
  Stats,
  Title,
  Select,
  Switch,
  Reset,
  Chart,
  Table,
  Bars,
  Note,
  Blank,
  Card,
  blue,
  teal,
  amber,
  red,
  grey,
  num,
  money,
  pct,
  short,
  nice,
  rate,
  tip,
  sum,
  plot,
  line,
} from "./ui";
type Point = [number, number, number, number, number, number];
type Segment = [string, (Point | null)[]];
const titles = ["Receipts", "Baskets", "Households"],
  indices = [0, 4, 5];
export function Overview({ rows }: { rows: Segment[] }) {
  const [segment, S] = useState(""),
    [week, W] = useState(""),
    [metric, M] = useState(0);
  const series = (rows.find(([name]) => name === segment) ?? rows[0])[1],
    w = Number(week),
    r = series[w],
    weeks = series.slice(1);
  const details = rows
    .slice(1)
    .flatMap(([name, a]) =>
      a[w] && (!segment || segment === name) ? [{ name, v: a[w]! }] : [],
    )
    .sort((a, b) => b.v[0] - a.v[0]);
  const share = r ? rate(r[1], r[2]) : null;
  const y = indices[metric],
    tint = [teal, blue, amber][metric];
  const trend = plot(
    weeks.map((_, i) => i + 1),
    [
      line(
        titles[metric],
        weeks.map((p) => p?.[y] ?? null),
        tint,
      ),
    ],
    (n) => (metric ? "" : "$") + short(n),
  );
  const labels = details.slice(0, 7);
  function hover(i: number) {
    const v = weeks[i];
    return tip(
      "Week " + (i + 1),
      v
        ? [
            ["Receipts", money(v[0])],
            ["Shopping baskets", num(v[4])],
            ["Active households", num(v[5])],
            ["Placement", v[2] ? pct(v[1] / v[2]) : "Coverage unavailable"],
            ...(v[2]
              ? [
                  ["Placed / covered", money(v[1]) + " / " + money(v[2])] as [
                    string,
                    string,
                  ],
                ]
              : []),
            ["Per active buyer", money(rate(v[0], v[5]))],
          ]
        : [["Activity", "No observations"]],
    );
  }
  return (
    <>
      <Title
        title="Commercial Overview"
        sub="Track spending, participation and merchandising across the panel."
      >
        <Select
          icon={Layers}
          name="Department and category"
          all="Full panel"
          options={rows.slice(1).map(([n]) => n)}
          value={segment}
          set={S}
        />
        <Select
          icon={CalendarDays}
          name="Week"
          all="All weeks"
          options={weeks.map((_, i) => [String(i + 1), "Week " + (i + 1)])}
          value={week}
          set={W}
        />
        <Reset
          click={() => {
            S("");
            W("");
            M(0);
          }}
        />
      </Title>
      <Stats
        items={[
          ["Retailer receipts", money(r?.[0]), Wallet, teal],
          ["Shopping baskets", num(r?.[4]), ShoppingBasket, blue],
          ["Active households", num(r?.[5]), Users, amber],
          ["Per basket", money(r ? rate(r[0], r[4]) : null), ReceiptText, teal],
          ["Placement share", pct(share), Store, blue],
          [
            "Discount share",
            pct(r ? rate(r[3], r[0]) : null),
            BadgePercent,
            amber,
          ],
        ]}
      />
      <div className="grid wide">
        <Card
          title="Weekly trend"
          sub={
            week
              ? "Week " + week + " selected · Full trend shown for context"
              : "All " + weeks.length + " weeks · Select a point to focus"
          }
          action={
            <Switch
              label="Trend metric"
              labels={titles}
              value={metric}
              set={M}
            />
          }
        >
          <Chart
            name={"Weekly " + titles[metric]}
            steps={weeks.length}
            height={262}
            onPoint={(i) => W(String(i + 1))}
            options={{
              ...trend,
              xAxis: {
                ...trend.xAxis,
                axisLabel: {
                  ...trend.xAxis.axisLabel,
                  interval:
                    Math.max(
                      1,
                      Math.floor(
                        weeks.length / (window.innerWidth < 620 ? 6 : 11),
                      ),
                    ) - 1,
                },
              },
              series: [
                {
                  ...trend.series[0],
                  markLine: week
                    ? {
                        silent: true,
                        symbol: "none",
                        lineStyle: { color: amber },
                        label: { show: false },
                        data: [{ xAxis: w - 1 }],
                      }
                    : undefined,
                },
              ],
              tooltip: { formatter: (p: any) => hover(p[0]?.dataIndex ?? -1) },
            }}
          />
          <div className="chartfoot">
            <span>Receipts per active buyer</span>
            <b>{money(r ? rate(r[0], r[5]) : null)}</b>
          </div>
        </Card>
        <Card
          title="Category contribution"
          sub={
            segment
              ? "Share within selection · Select again to clear"
              : "Selected high-participation segments · Share of panel receipts"
          }
          cls="mix"
        >
          {r && labels.length ? (
            <Bars
              rows={labels.map(({ name, v }) => [
                nice(name),
                v[0],
                labels[0].v[0],
                pct(rate(v[0], r[0])),
                teal,
                () => S(segment ? "" : name),
              ])}
            />
          ) : (
            <Blank />
          )}
        </Card>
      </div>
      <div className="grid wide">
        <Card
          title="Commercial detail"
          sub="Selected segments with at least 20 active households every week. Counts overlap. The panel includes all segments."
        >
          <Table
            key={week + segment}
            label="segments"
            rows={details}
            search={(a) => a.name}
            action={(a) => S(segment ? "" : a.name)}
            sort={1}
            desc
            limit={7}
            cols={[
              ["Department / category", (a) => a.name, (a) => nice(a.name)],
              ["Receipts", (a) => a.v[0], (a) => money(a.v[0])],
              [
                "Share",
                (a) => rate(a.v[0], r![0]),
                (a) => pct(rate(a.v[0], r![0])),
              ],
              ["Baskets", (a) => a.v[4], (a) => num(a.v[4])],
              ["Buyers", (a) => a.v[5], (a) => num(a.v[5])],
            ]}
          />
        </Card>
        <Card
          title="Merchandising mix"
          sub="Share of receipts with known placement coverage"
        >
          {r && share != null ? (
            <>
              <div className="donut">
                <Chart
                  name="Placement share"
                  height={184}
                  options={{
                    tooltip: {
                      trigger: "item",
                      formatter: (p: any) =>
                        tip(p.name, [
                          ["Receipts", money(p.value)],
                          ["Share", pct(p.value / r[2])],
                        ]),
                    },
                    series: [
                      {
                        type: "pie",
                        radius: ["68%", "89%"],
                        label: { show: false },
                        data: [
                          { name: "With placement", value: r[1] },
                          {
                            name: "No recorded placement",
                            value: r[2] - r[1],
                            itemStyle: { color: "#3b567b" },
                          },
                        ],
                      },
                    ],
                  }}
                />
                <strong>
                  {pct(share)}
                  <small>With placement</small>
                </strong>
              </div>
              <dl>
                <div>
                  <dt>
                    <em style={{ color: teal }} />
                    With placement
                  </dt>
                  <dd>{money(r[1])}</dd>
                </div>
                <div>
                  <dt>
                    <em style={{ color: "#6486b5" }} />
                    No recorded placement
                  </dt>
                  <dd>{money(r[2] - r[1])}</dd>
                </div>
                <div>
                  <dt>Outside coverage</dt>
                  <dd>{money(r[0] - r[2])}</dd>
                </div>
              </dl>
            </>
          ) : (
            <Blank>
              {r
                ? "Coverage unavailable"
                : "No observations for this selection."}
            </Blank>
          )}
          <Note>
            Early weeks reflect changes in panel participation. Panel totals
            include coupon-coded categories. These labels do not identify
            redemptions. Discounts can coincide with placement.
          </Note>
        </Card>
      </div>
    </>
  );
}
