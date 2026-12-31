import { createRoot } from "react-dom/client";
import { useState, useEffect } from "react";
import {
  LayoutDashboard,
  BadgePercent,
  Megaphone,
  Boxes,
  SlidersHorizontal,
  ChartNoAxesCombined,
  Database,
  FlaskConical,
  BookOpen,
} from "lucide-react";
import { Modal } from "./ui";
import { Overview } from "./Overview";
import { Promotions, Campaigns } from "./Marketing";
import { Portfolio } from "./Portfolio";
import "./style.css";

const pages = [
  "Overview",
  "Promotions",
  "Campaigns",
  "Assortment",
  "Simulator",
];
const icons = [
  LayoutDashboard,
  BadgePercent,
  Megaphone,
  Boxes,
  SlidersHorizontal,
];
const files = ["overview", "promos", "campaigns", "portfolio", "portfolio"];
const cache = new Map<string, any>();
function route() {
  return Math.max(
    0,
    pages.findIndex((x) => x.toLowerCase() === location.hash.slice(1)),
  );
}
function App() {
  const [page, Page] = useState(route),
    [data, Data] = useState<Record<string, any>>({}),
    [error, ErrorMsg] = useState(""),
    [read, Read] = useState(false),
    [focus, Focus] = useState("");
  const name = files[page];
  useEffect(() => {
    function go() {
      Page(route());
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);
  useEffect(() => {
    document.title = pages[page] + " · RetailLens";
    ErrorMsg("");
    if (cache.has(name)) return;
    const ctrl = new AbortController();
    fetch(import.meta.env.BASE_URL + "data/" + name + ".json", {
      signal: ctrl.signal,
    })
      .then((r) => {
        if (!r.ok) throw Error("missing");
        return r.json();
      })
      .then((r) => {
        if (r.mode !== "summary") throw Error("edition");
        cache.set(name, r.rows);
        Data((v) => ({ ...v, [name]: r.rows }));
      })
      .catch(() => {
        if (!ctrl.signal.aborted)
          ErrorMsg(
            "Could not verify this data pack. Check the build and reload.",
          );
      });
    return () => ctrl.abort();
  }, [name, page]);
  return (
    <>
      <a
        className="skip"
        href="#content"
        onClick={(e) => {
          e.preventDefault();
          document.querySelector("main")?.focus();
        }}
      >
        Skip to report
      </a>
      <div className="mast">
        <div className="container top">
          <div className="brand">
            <span>
              <ChartNoAxesCombined size={25} strokeWidth={2.5} />
            </span>
            Retail<b>Lens</b>
          </div>
          <nav aria-label="Report pages">
            {pages.map((s, i) => {
              const Icon = icons[i];
              return (
                <a
                  key={s}
                  aria-current={page === i ? "page" : undefined}
                  href={"#" + s.toLowerCase()}
                >
                  <Icon size={17} />
                  {s}
                </a>
              );
            })}
          </nav>
          <button className="guide" onClick={() => Read(true)}>
            <BookOpen size={17} />
            Guide
          </button>
        </div>
      </div>
      <main className="container" id="content" tabIndex={-1}>
        <div className="context">
          <span>Promotion &amp; Assortment Intelligence</span>
          <strong>
            <Database size={14} />
            Academic portfolio · Aggregate findings
          </strong>
        </div>
        {error && <div role="alert">{error}</div>}
        {!data[name] && !error && (
          <div className="blank" role="status">
            Loading {pages[page]}…
          </div>
        )}
        {data.overview && (
          <div hidden={page !== 0}>
            <Overview rows={data.overview} />
          </div>
        )}
        {data.promos && (
          <div hidden={page !== 1}>
            <Promotions data={data.promos} />
          </div>
        )}
        {data.campaigns && (
          <div hidden={page !== 2}>
            <Campaigns rows={data.campaigns} />
          </div>
        )}
        {data.portfolio && (
          <div hidden={page < 3}>
            <Portfolio
              data={data.portfolio}
              category={focus}
              setCategory={Focus}
              simulator={page === 4}
            />
          </div>
        )}
        <footer>
          RetailLens{" "}
          <span>
            <a href="https://www.dunnhumby.com/source-files/" rel="noreferrer">
              dunnhumby · The Complete Journey
            </a>
          </span>
          <span>Currency in USD</span>
        </footer>
      </main>
      {read && (
        <Modal title="Reading RetailLens" close={() => Read(false)}>
          <p>
            This academic project uses dunnhumby’s The Complete Journey. The
            selected panel cannot represent all shoppers. This website shows
            grouped observations only. Some controls from the original Power BI
            report require more detailed records and remain private.
          </p>
          <h3>Controls and scope</h3>
          <p>
            Choose one segment and one week, or clear either. Weekly points
            retain the category filter. Click a point to focus a week. Use the
            arrow keys on line charts and Enter to select a point.
          </p>
          <p>
            Promotion intervals and sensitivity stay at category scope. Campaign
            assignments can overlap. The simulator shows full-portfolio counts
            and reach. Reset restores the five default thresholds.
          </p>
          <h3>Evidence limits</h3>
          <p>
            Retailer receipts include manufacturer reimbursement. Placement is
            recorded support, not proof of exposure or purchase intent. Gaps are
            descriptive. Review switching evidence and availability before
            considering a range change.
          </p>
        </Modal>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
