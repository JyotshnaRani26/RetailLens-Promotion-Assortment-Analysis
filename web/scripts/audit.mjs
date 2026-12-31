import { readFile, readdir, writeFile, mkdir, lstat } from "node:fs/promises";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
const expected = JSON.parse(await readFile("reviewed.json", "utf8"));
const hashes = {};
const digest = (v) => createHash("sha256").update(v).digest("hex");
await mkdir("dist/data", { recursive: true });
for (const name of ["overview", "promos", "campaigns", "portfolio"]) {
  const raw = await readFile("findings/" + name + ".json");
  assert(digest(raw) === expected[name], "Approval fingerprint mismatch");
  const pack = JSON.parse(raw);
  assert(pack.mode === "summary");
  const input = raw.toString();
  assert(
    !/"(?:event|sku|peer|pack|store_id|buyer_id|product_id|household_key|basket_id|states|rules|items|reach|profiles?|transactions?)"\s*:/i.test(
      input,
    ),
  );
  if (name === "portfolio") {
    assert(pack.rows.settings.length === 243);
    assert(
      pack.rows.settings.every(
        (r) =>
          r.length === 9 &&
          r[6].length === 4 &&
          r[6].every((g) => g.length === 6) &&
          ((r[7] === null && r[8] === null) || (r[7] >= 100 && r[8] > 0)),
      ),
    );
    assert(pack.rows.bands.every((r) => r.size >= 15));
  }
  if (name === "promos")
    assert(
      pack.rows.groups.every((r) => r.count >= 5) &&
        pack.rows.tests.every((r) => r.events >= 10),
    );
  if (name === "campaigns")
    assert(
      pack.rows.matched.every(
        (r) => r.redeeming >= 10 && r.recipients >= 50 && r.pairs >= 30,
      ),
    );
  if (name === "overview")
    assert(
      pack.rows.every(
        (r) =>
          r[1].length === 103 &&
          r[1].every((a) => a.length === 6 && a[5] >= 20),
      ),
    );
  await writeFile("dist/data/" + name + ".json", raw);
}
async function audit(dir) {
  for (const name of await readdir(dir)) {
    const path = dir + "/" + name;
    const stat = await lstat(path);
    assert(!stat.isSymbolicLink());
    if (stat.isDirectory()) {
      assert(["dist/assets", "dist/data"].includes(path));
      await audit(path);
      continue;
    }
    assert(
      stat.isFile() &&
        /^dist\/(assets\/index-[\w-]+\.(js|css)|data\/(promos|campaigns|overview|portfolio)\.json|index\.html)$/.test(
          path,
        ),
    );
    const raw = await readFile(path);
    const s = new TextDecoder("utf8", { fatal: true }).decode(raw);
    assert(
      !/[\x00]|[a-z]:[\\/]+users[\\/]|[\\/]onedrive[\\/]|postgres(?:ql)?:\/\/|-----BEGIN .*PRIVATE KEY|gh[pousr]_[a-z0-9]{30,}|household_key|basket_id|product_id|\.abf\b|\.pbix\b|sourceMappingURL=/i.test(
        s,
      ),
      "Inspect " + path,
    );
    if (path === "dist/index.html")
      assert(s.includes("/RetailLens-Promotion-Assortment-Analysis/assets/"));
    hashes[path] = digest(raw);
  }
}
await audit("dist");
assert(Object.keys(hashes).length === 7);
console.log(hashes);
await writeFile(
  "deployment-inventory.local.json",
  JSON.stringify(hashes, null, 2),
);
