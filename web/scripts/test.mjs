import { preview } from "vite";
import { chromium } from "playwright-core";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import assert from "node:assert/strict";
const demo = false;
const target = join(
  process.env.LOCALAPPDATA,
  "RetailLens",
  "Web",
  "grouped-evidence",
);
await mkdir(target, { recursive: true });
const server = await preview({
  mode: "production",
  preview: { host: "127.0.0.1", port: 4173 },
});
const root = process.env.PUBLISHED_URL || server.resolvedUrls.local[0];
const browser = await chromium.launch({ channel: "msedge", headless: true });
const pages = [
  "Overview",
  "Promotions",
  "Campaigns",
  "Assortment",
  "Simulator",
];
const errors = [];

const { readFile } = await import("node:fs/promises");
async function pack(key) {
  const file = "dist/data/";
  return JSON.parse(await readFile(file + key + ".json", "utf8")).rows;
}
const overview = await pack("overview"),
  promo = await pack("promos"),
  campaigns = await pack("campaigns"),
  portfolio = await pack("portfolio");
const money = (n) =>
    n.toLocaleString("en-US", { style: "currency", currency: "USD" }),
  num = (n) => n.toLocaleString("en-US");
try {
  for (const width of [1440, 390]) {
    const mobile = width < 500;
    const page = await browser.newPage({
      viewport: { width, height: mobile ? 844 : 960 },
      isMobile: mobile,
      hasTouch: mobile,
    });
    page.setDefaultTimeout(10000);
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    page.on("response", (r) => {
      if (r.status() >= 400) errors.push(new URL(r.url()).pathname);
    });
    await page.goto(root);
    const role = (kind, name) => page.getByRole(kind, { name, exact: true });
    const click = async (b) => (mobile ? b.tap() : b.click());
    const button = (name) => click(role("button", name));
    const select = (name, x) => role("combobox", name).selectOption(String(x));
    const visit = async (name) => {
      await click(role("link", name));
      await page.locator("h1:visible").waitFor();
      await page.waitForTimeout(150);
    };
    const stats = async (values) => {
      const v = await page.locator(".stat strong:visible").allTextContents();
      assert.deepEqual(v.slice(0, values.length), values);
    };
    const chart = page.locator(".chart:visible").first();
    await chart.waitFor();
    await page.keyboard.press("Tab");
    assert(
      await page.evaluate(() =>
        document.activeElement.classList.contains("skip"),
      ),
    );
    await page.keyboard.press("Enter");
    assert(
      await page.evaluate(() => document.activeElement.tagName === "MAIN"),
    );
    await button("Guide");
    await page.keyboard.press("Escape");
    await page.locator("dialog").waitFor({ state: "detached" });
    const first = overview[0][1][1];
    for (const mode of ["Receipts", "Baskets", "Households"]) {
      await click(
        role("group", "Trend metric").getByRole("button", {
          name: mode,
          exact: true,
        }),
      );
      await page.mouse.move(1, 1);
      await chart.focus();
      await page.keyboard.press("Home");
      await chart.getByText("Coverage unavailable", { exact: true }).waitFor();
      assert((await chart.innerText()).includes(num(first[5])));
      await page.keyboard.press("Enter");
      await stats([money(first[0]), num(first[4]), num(first[5])]);
      await page.keyboard.press("Escape");
    }
    await select("Week", 52);
    const check = overview[0][1][52];
    await stats([money(check[0]), num(check[4]), num(check[5])]);
    await select("Department and category", overview[1][0]);
    await select("Week", "");
    const row = overview[1][1][0];
    await stats([money(row[0]), num(row[4]), num(row[5])]);
    await button("Reset");
    if (!mobile) {
      await chart.scrollIntoViewIfNeeded();
      const b = await chart.boundingBox();
      await page.mouse.move(b.x + b.width * 0.58, b.y + 120);
      await chart.getByText("Per active buyer", { exact: true }).waitFor();
      await page.screenshot({ path: join(target, "trend-tooltip.png") });
    }
    console.log(width, "keyboard, three trends, tooltip, week, segment passed");
    await visit("Promotions");
    const e = promo.groups.find((g) => g.scope === "Category");
    await select("Promotion category", e.label);
    const gaps = await page.locator(".stat strong:visible").allTextContents();
    assert.deepEqual(gaps.slice(1, 5), [
      num(e.count),
      money(e.series[4] - e.baseline),
      money(e.post_gap),
      money(e.net),
    ]);
    const p = promo.groups.find((g) => g.scope === "Mechanism");
    await select("Placement", p.label);
    assert.equal(await role("combobox", "Promotion category").inputValue(), "");
    assert.equal(
      await page.locator(".stat strong:visible").nth(1).textContent(),
      num(p.count),
    );
    await button("Reset");
    await visit("Campaigns");
    await button("Inspect campaign 18");
    const a = campaigns.matched.find((x) => x.Campaign === 18);
    await stats([num(a.recipients), num(a.redeeming)]);
    await select("Campaign type", "TypeB");
    await stats([
      num(campaigns.totals.find((x) => x.Type === "TypeB").recipients),
    ]);
    await button("Reset");
    await visit("Assortment");
    const cat = portfolio.cats[0];
    await select("Assortment category", cat);
    await stats([
      num(portfolio.settings[121][6][0].slice(0, 5).reduce((x, y) => x + y, 0)),
    ]);
    const scanner = role("region", "rank bands");
    await click(scanner.getByRole("button", { name: "Products", exact: true }));
    assert.equal(
      await scanner.locator("th[aria-sort=ascending]").innerText(),
      "Products",
    );
    await click(scanner.locator("tbody .link").first());
    await button("Clear selection");
    await button("Reset");
    await page.getByRole("searchbox", { name: "Search rank bands" }).fill(cat);
    assert((await scanner.locator("tbody tr").count()) > 0);
    // Switching to one recommendation removes the previous sort column.
    const decisions = role("region", "category decisions");
    await click(decisions.getByRole("button", { name: "Products", exact: true }));
    const decision = page.locator(".distribution:visible button").first();
    await click(decision);
    assert.equal(await decisions.locator("th").count(), 3);
    await click(decision);
    assert.equal(await decisions.locator("th").count(), 7);
    await visit("Simulator");
    const threshold = async (name, value) =>
      click(
        role("group", name).getByRole("button", { name: value, exact: true }),
      );
    await threshold("Switchers", "2");
    const totals = portfolio.settings[118],
      n = (i) => num(totals[6].reduce((a, b) => a + b[i], 0));
    assert.equal(
      await page.locator(".stat strong:visible").nth(3).innerText(),
      n(3),
    );
    assert.equal(
      await page.locator(".stat strong:visible").nth(4).innerText(),
      n(5),
    );
    await threshold("Receipt percentile", "35");
    await threshold("Minimum buyers", "8");
    await threshold("Weak repeat", "15%");
    await threshold("Loyal repeat", "35%");
    assert(
      (await page.locator(".scope").innerText()).includes("Scenario 1 of 243"),
    );
    await button("Reset defaults");
    assert((await page.locator(".scope").innerText()).includes("Scenario 122"));
    const d = portfolio.settings[121];
    await stats([
      num(d[6].reduce((a, b) => a + b[2] + b[3], 0)),
      money(d[8]),
      num(d[7]),
    ]);
    console.log(width, "aggregate controls verified");
    await visit("Overview");
    for (const name of pages) {
      if (name !== "Overview")
        await page.getByRole("link", { name, exact: true }).click();
      const view = page
        .locator("main > div:not([hidden])")
        .filter({ has: page.locator("h1") });
      await view.locator("h1").waitFor({ timeout: 8000 });
      await page.waitForTimeout(450);
      if (!mobile && ["Assortment", "Simulator"].includes(name)) {
        for (const w of [1024, 1280, width]) {
          await page.setViewportSize({ width: w, height: 960 });
          assert(
            await decisions.evaluate((el) => el.scrollWidth <= el.clientWidth),
            name + " category table overflow at " + w,
          );
        }
      }
      const flaws = await page.evaluate(() => [
        document.documentElement.scrollWidth,
        window.innerWidth,
        ...[
          ...document.querySelectorAll(".stat strong,h1,nav a,.switch, .card"),
        ]
          .filter((el) => el.clientWidth && el.scrollWidth > el.clientWidth + 2)
          .map(
            (el) =>
              el.className + " " + el.scrollWidth + " vs " + el.clientWidth,
          ),
      ]);
      console.log(
        name,
        flaws.join(" "),
        await view.locator(".stat strong").allInnerTexts(),
      );
      if (flaws[0] > flaws[1] || flaws.length > 2)
        errors.push(name + " overflow " + flaws);
      if (name === "Promotions")
        assert(
          await view
            .locator("canvas")
            .nth(1)
            .evaluate((c) => {
              const ctx = c.getContext("2d");
              const pixels = ctx.getImageData(0, 0, c.width, c.height).data;
              let n = 0;
              for (let i = 0; i < pixels.length; i += 4)
                if (
                  pixels[i + 1] > 135 &&
                  pixels[i + 2] > 90 &&
                  pixels[i + 3] > 200
                )
                  n++;
              return n > 1500;
            }),
          "Waterfall bars missing",
        );
      await page.screenshot({
        path: join(target, width + "-" + name + ".png"),
        fullPage: true,
      });
    }

    await page.close();
  }
  assert.deepEqual(errors, []);
  console.log("No console or HTTP errors");
} finally {
  await browser.close();
  await server.close();
}
