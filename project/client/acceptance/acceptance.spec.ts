// quality/acceptance A1–A13: each check runs the whole flow through the UI, from the real data to a result on screen.
// Run with `npm run acceptance` (see playwright.acceptance.config.ts). Nothing here is mocked.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map; __sctPainted?: string; __sctAreas?: string; __sctDistrict?: string };
const DB = process.env.SCT_ACCEPTANCE_DB ?? "sct";
const CENTRE: [number, number] = [23.3219, 42.6977];
const STREET: [number, number] = [23.3418038, 42.6873986];        // a main street near the centre (works, A4)

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.loaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 120_000 });
}
const px = (page: Page, ll: [number, number]) => page.evaluate((c) => {
  const m = (window as unknown as W).__sctMap; const p = m.project(c); const r = m.getCanvas().getBoundingClientRect();
  return { x: r.left + p.x, y: r.top + p.y };
}, ll);
const jump = async (page: Page, center: [number, number], zoom: number) => {
  await page.evaluate(([c, z]) => (window as unknown as W).__sctMap.jumpTo({ center: c as [number, number], zoom: z as number }), [center, zoom] as const);
  await idle(page);
};

/** Open the app fresh and run the scenario once (the first run starts from the results panel). */
async function start(page: Page, run = true) {
  await page.goto("/");
  await idle(page);
  if (run) {
    await page.getByRole("button", { name: "Run a scenario" }).click();
    await kpisReady(page);
  }
}
async function kpisReady(page: Page, svc = "ambulance") {
  await expect(page.getByTestId(`headline-${svc}`)).toBeVisible({ timeout: 180_000 });
  await expect(page.locator(".kpi-block.kpi-stale")).toHaveCount(0, { timeout: 180_000 });
}
const headlineDiff = (page: Page, svc = "ambulance") => page.getByTestId(`headline-${svc}`).locator(".kpi-diff");

/** Turn compare on against the unchanged twin and wait for its table. */
async function compareWithTwin(page: Page) {
  await page.getByTestId("results-panel").getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByTestId("compare-side")).toHaveValue("twin");
  await expect(page.getByTestId("compare-kpis")).toBeVisible({ timeout: 300_000 });
  await expect(page.locator(".compare .kpi-stale")).toHaveCount(0, { timeout: 300_000 });
  return page.getByTestId("compare-kpis").locator("tr.compare-headline td").nth(2);
}

/** Streets on the difference map: how many are slower (orange side) and faster (purple side). */
const diffCounts = (page: Page) => page.evaluate(() => {
  const m = (window as unknown as W).__sctMap;
  const ids = new Set(m.queryRenderedFeatures(undefined, { layers: ["streets"] }).map((f) => Number(f.id)));
  let slower = 0, faster = 0;
  for (const id of ids) {
    const c = m.getFeatureState({ source: "streets", sourceLayer: "streets", id }).colour as string | undefined;
    if (!c || c === "#F2F2F2") continue;
    const r = parseInt(c.slice(1, 3), 16), b = parseInt(c.slice(5, 7), 16);
    if (r > b) slower++; else faster++;
  }
  return { slower, faster };
});

/** The nearest long two-way street to `near`, as a point to click. */
const aStreet = (page: Page, near: [number, number]) => page.evaluate((n) => {
  const m = (window as unknown as W).__sctMap;
  const r = m.getCanvas().getBoundingClientRect();
  const feats = m.queryRenderedFeatures(undefined, { layers: ["streets"] });
  const key = (f: typeof feats[number]) => `${f.properties.from_node}-${f.properties.to_node}`;
  const keys = new Set(feats.map(key));
  const c = m.project(n);
  let best: { x: number; y: number; d: number } | null = null;
  for (const f of feats) {
    if (f.geometry.type !== "LineString" || f.properties.road_type === "service") continue;
    if (!keys.has(`${f.properties.to_node}-${f.properties.from_node}`)) continue;
    const cs = f.geometry.coordinates as [number, number][];
    const a = m.project(cs[0]), b = m.project(cs[cs.length - 1]);
    if (Math.hypot(a.x - b.x, a.y - b.y) < 40) continue;
    const p = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
    const d = Math.hypot(p.x - c.x, p.y - c.y);
    if (!best || d < best.d) best = { x: r.left + p.x, y: r.top + p.y, d };
  }
  return best;
}, near);

const nextWeekday = () => {
  const d = new Date();
  do d.setDate(d.getDate() + 1); while (d.getDay() === 0 || d.getDay() === 6);
  return d.toISOString().slice(0, 10);
};

test("A1: open the app: map, KPIs and data age show for now", async ({ page }) => {
  await start(page, false);
  const streets = await page.evaluate(() => (window as unknown as W).__sctMap.querySourceFeatures("streets", { sourceLayer: "streets" }).length);
  expect(streets).toBeGreaterThan(1000);
  await expect(page.getByTestId("data-ages")).toContainText("Roads");
  await expect(page.getByTestId("data-ages")).toContainText(/Roads\s*(up to date|\d+ (h|days?) old)/);
  await expect(page.getByTestId("scenario-list")).toContainText("Live weather");
  await page.getByRole("button", { name: "Run a scenario" }).click();
  await kpisReady(page);
  await expect(page.getByTestId("headline-ambulance")).toContainText(/\d+\.\d%/);
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.includes("|ambulance|"), undefined, { timeout: 120_000 });
  await page.screenshot({ path: "../board/shots/P8-13/a1.png" });
});

test("A2: switch service, view and limit: the map and legend change", async ({ page }) => {
  await start(page);
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.includes("|ambulance|"), undefined, { timeout: 120_000 });
  await page.getByRole("button", { name: "Service: Ambulance" }).click();
  await page.getByRole("listbox", { name: "Service" }).getByRole("option", { name: /Fire/ }).click();
  await expect(page.getByTestId("limit-box")).toContainText("10 min");
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.includes("|fire|"), undefined, { timeout: 120_000 });
  await page.getByRole("button", { name: "View: Streets" }).click();
  await page.getByRole("listbox", { name: "View" }).getByRole("option", { name: /Areas/ }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctAreas?.startsWith("fire|600|true"), undefined, { timeout: 180_000 });
  await page.getByRole("button", { name: "Change the time limit" }).click();
  await page.getByLabel("Limit in minutes").fill("15");
  await page.getByRole("button", { name: "Apply" }).click();
  await expect(page.getByTestId("limit-box")).toContainText("15 min");
  await page.waitForFunction(() => (window as unknown as W).__sctAreas?.startsWith("fire|900|true"), undefined, { timeout: 180_000 });
  await kpisReady(page, "fire");
  await idle(page);
  await page.screenshot({ path: "../board/shots/P8-13/a2.png" });
});

test("A3: rush hour in snow: KPIs drop compared with empty roads", async ({ page }) => {
  await start(page);
  const list = page.getByTestId("scenario-list");
  await list.getByRole("button").first().click();
  const editor = page.getByTestId("time-editor");
  await editor.getByLabel("Date").fill(nextWeekday());
  await editor.getByLabel("Hour").selectOption("08");
  await list.getByRole("button").first().click();
  await list.getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Snow" }).check();
  await list.getByRole("button", { name: /Snow/ }).click();
  await page.getByLabel("Compared with").selectOption("empty_roads");
  await kpisReady(page);
  await expect(headlineDiff(page)).toHaveAttribute("data-better", "worse", { timeout: 180_000 });
  await expect(headlineDiff(page)).toContainText("−");
  await page.screenshot({ path: "../board/shots/P8-13/a3.png" });
});

test("A4: close a street: times behind it get worse; the unchanged twin shows the difference", async ({ page }) => {
  await start(page, false);
  await jump(page, STREET, 16);
  const s = (await aStreet(page, STREET))!;
  await page.getByTestId("task-mode").selectOption("works");
  await page.getByRole("button", { name: "Works", exact: true }).click();
  await page.mouse.click(s.x, s.y);
  await expect(page.getByTestId("scenario-list")).toContainText(/Segment \d+, closed/);
  await page.keyboard.press("Escape");
  const diff = await compareWithTwin(page);
  await expect(diff).not.toHaveAttribute("data-better", "better");
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.startsWith("compare|"), undefined, { timeout: 120_000 });
  await jump(page, STREET, 13);
  const c = await diffCounts(page);
  expect(c.slower).toBeGreaterThan(50);                                   // streets behind it are slower
  expect(c.slower).toBeGreaterThan(c.faster * 10);
  await page.screenshot({ path: "../board/shots/P8-13/a4.png" });
});

test("A5: add a station and set its crews: coverage around it improves", async ({ page }) => {
  await start(page, false);
  await jump(page, [23.3, 42.66], 12);
  await page.getByTestId("task-mode").selectOption("stations");
  await page.getByRole("button", { name: "Station", exact: true }).click();
  const editor = page.getByTestId("station-editor");
  await editor.getByRole("radio", { name: "Ambulance" }).click();
  await editor.getByRole("button", { name: "More: Crews" }).click();
  const p = await px(page, [23.3, 42.66]);
  await page.mouse.click(p.x, p.y);
  await expect(page.getByTestId("scenario-list")).toContainText("Ambulance · 2 crews");
  await page.keyboard.press("Escape");
  const diff = await compareWithTwin(page);
  await expect(diff).toHaveAttribute("data-better", "better");
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.startsWith("compare|"), undefined, { timeout: 120_000 });
  const c = await diffCounts(page);
  expect(c.faster).toBeGreaterThan(c.slower);
  await page.screenshot({ path: "../board/shots/P8-13/a5.png" });
});

test("A6: make crews busy: coverage drops where they were", async ({ page }) => {
  await start(page, false);
  await jump(page, [23.332168, 42.704408], 12);
  await page.getByTestId("task-mode").selectOption("stations");
  await page.getByRole("button", { name: "Crews", exact: true }).click();
  await page.locator('[data-station="a01"]').click();
  const editor = page.getByTestId("station-editor");
  await editor.getByRole("button", { name: "More: Busy" }).click();
  await editor.getByRole("button", { name: "More: Busy" }).click();
  await expect(page.getByTestId("scenario-list")).toContainText("2 busy");
  await page.keyboard.press("Escape");
  const diff = await compareWithTwin(page);
  await expect(diff).toHaveAttribute("data-better", "worse");
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.startsWith("compare|"), undefined, { timeout: 120_000 });
  const c = await diffCounts(page);
  expect(c.slower).toBeGreaterThan(c.faster);
  await page.screenshot({ path: "../board/shots/P8-13/a6.png" });
});

test("A7: an incident needing 3 fire crews: routes from the stations that send them show", async ({ page }) => {
  await start(page, false);
  await jump(page, CENTRE, 12.5);
  await page.getByTestId("task-mode").selectOption("incident");
  await page.getByRole("button", { name: "Incident", exact: true }).click();
  const editor = page.getByTestId("incident-editor");
  await editor.getByRole("button", { name: "Fewer: Ambulance crews needed" }).click();
  for (let k = 0; k < 3; k++) await editor.getByRole("button", { name: "More: Fire crews needed" }).click();
  const p = await px(page, CENTRE);
  await page.mouse.click(p.x, p.y);
  await expect(page.getByTestId("scenario-list")).toContainText("0 ambulance · 3 fire");
  await page.getByRole("button", { name: "View: Streets" }).click();
  await page.getByRole("listbox", { name: "View" }).getByRole("option", { name: /Routes/ }).click();
  await expect(page.getByTestId("routes-box")).toBeVisible();
  // one label per sending station on its route: 3 crews from stations of 2 crews means at least two stations
  const sent = page.locator(".route-label:not(.faded)");
  await expect.poll(() => sent.count(), { timeout: 180_000 }).toBeGreaterThanOrEqual(2);
  const crews = (await sent.allInnerTexts()).reduce((n, s) => n + Number(/^(\d+) crews?/.exec(s)?.[1] ?? 0), 0);
  expect(crews).toBe(3);
  await page.screenshot({ path: "../board/shots/P8-13/a7.png" });
});

test("A8: place a future district: it connects and its people appear in the KPIs", async ({ page }) => {
  const total = async () => {
    await page.getByTestId("results-panel").getByRole("button", { name: "Open full results" }).click();
    const t = page.getByTestId("district-table");
    await expect(t).toBeVisible();
    await expect(t).not.toHaveClass(/kpi-stale/, { timeout: 180_000 });
    const n = await t.locator("tbody tr").evaluateAll((rows) =>
      rows.reduce((s, r) => s + Number((r.querySelectorAll("td")[0]?.textContent ?? "0").replace(/[^\d]/g, "")), 0));
    await page.getByRole("button", { name: "Back to map" }).click();
    return n;
  };
  await start(page);
  const before = await total();
  await idle(page);
  await jump(page, [23.34, 42.676], 14);
  await page.getByTestId("task-mode").selectOption("district");
  await page.getByRole("button", { name: "District", exact: true }).click();
  await page.getByTestId("district-picker").getByRole("option").filter({ hasText: "Block quarter" }).click();
  const p = await px(page, [23.34, 42.676]);
  await page.mouse.move(p.x, p.y);
  // Hold the real request until the placement marker is visible, even with a warm cache.
  let release!: () => void;
  const ready = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/processes/additions/execution", async route => {
    await ready;
    await route.continue();
  }, { times: 1 });
  try {
    await page.mouse.click(p.x, p.y);
    await expect(page.locator(".district-loading")).toBeVisible({timeout: 5000});
    await page.screenshot({path: "../board/shots/P8-06/loading.png"});
  } finally { release(); }
  await page.waitForFunction(() => /^1\|\d+\|\d+$/.test((window as unknown as W).__sctDistrict ?? ""), undefined, { timeout: 180_000 });
  const [, links] = (await page.evaluate(() => (window as unknown as W).__sctDistrict!)).split("|").map(Number);
  await idle(page);
  await expect(page.locator(".district-loading")).toHaveCount(0);
  const drawn = await page.evaluate(() => ["district-roads", "district-buildings", "district-links"].map(layer =>
    (window as unknown as W).__sctMap.queryRenderedFeatures({ layers: [layer] }).length));
  expect(drawn.every(n => n > 0)).toBe(true);
  await expect(page.getByTestId("district-notices").locator("summary")).toContainText(/\d+ of \d+ gates not connected/);
  expect(links).toBeGreaterThan(0);                                       // it connects
  await kpisReady(page);
  await idle(page);
  await page.screenshot({ path: "../board/shots/P8-13/a8.png" });
  const after = await total();
  expect(after).toBeGreaterThan(before);                                  // its people are counted
});

test("A9: recommend 2 ambulance stations: points, real spots and explanations show; T1 is reported", async ({ page }) => {
  await start(page, false);
  await page.getByTestId("task-mode").selectOption("recommend");
  await page.getByRole("button", { name: "Recommend", exact: true }).click();
  const form = page.getByTestId("recommend-form");
  await expect(form.getByRole("group", { name: "Stations to add" })).toContainText("2");
  await form.getByRole("button", { name: "Recommend", exact: true }).click();
  const panel = page.getByTestId("recommend-panel");
  await expect(panel).toBeVisible({ timeout: 19 * 60_000 });
  await expect(page.locator(".recommend-point[data-recommend]")).toHaveCount(2);
  expect(await page.locator(".recommend-spot[data-spot]").count()).toBeGreaterThan(0);
  await expect(page.getByTestId("recommend-station-0")).toContainText(/A station in .+ adds [\d,]+ people within/);
  await expect(page.getByTestId("recommend-summary")).toContainText("Target T1");
  await page.screenshot({ path: "../board/shots/P8-13/a9.png" });
});

test("A10: compare two saved scenarios: tables and difference map show", async ({ page }) => {
  const stamp = Date.now();
  await start(page, false);
  const list = page.getByTestId("scenario-list");
  // B: snow
  await list.getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Snow" }).check();
  await list.getByRole("button", { name: /Snow/ }).click();             // close the editor
  await page.getByLabel("Scenario name").fill(`Acceptance B ${stamp}`);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("✓ Saved")).toBeVisible();
  // A: clear, saved as another
  await page.getByRole("toolbar").getByRole("button", { name: /^Scenario/ }).click();
  await page.getByRole("button", { name: /New scenario/ }).click();
  await list.getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Clear" }).check();
  await page.getByLabel("Scenario name").fill(`Acceptance A ${stamp}`);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("✓ Saved")).toBeVisible();
  await page.getByTestId("results-panel").getByRole("button", { name: "Compare", exact: true }).click();
  const side = page.getByTestId("compare-side");
  const value = await side.locator("option", { hasText: `Acceptance B ${stamp}` }).getAttribute("value");
  await side.selectOption(value!);
  await expect(page.getByTestId("compare-kpis")).toBeVisible({ timeout: 300_000 });
  await expect(page.locator(".compare .kpi-stale")).toHaveCount(0, { timeout: 300_000 });
  await expect(page.getByTestId("compare-kpis").locator("tr.compare-headline td").nth(2)).toHaveAttribute("data-better", /better|same/);
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.startsWith("compare|"), undefined, { timeout: 120_000 });
  const c = await diffCounts(page);
  expect(c.faster + c.slower).toBeGreaterThan(100);                      // clear against snow: the map shows the difference
  await page.getByTestId("compare-panel").getByRole("button", { name: "Open full comparison" }).click();
  await expect(page.getByTestId("compare-district-table").locator("tbody tr")).toHaveCount(24);
  await page.screenshot({ path: "../board/shots/P8-13/a10.png" });
});

test("A11: export PDF, CSV, link and GeoPackage; the link opens the same view", async ({ page }) => {
  await start(page, false);
  await jump(page, [23.35, 42.68], 13.4);
  const list = page.getByTestId("scenario-list");
  await list.getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Fog" }).check();
  const panel = page.getByTestId("results-panel");
  for (const [label, ext, head] of [["PDF report", "pdf", "%PDF"], ["CSV", "csv", "﻿"], ["GeoPackage", "gpkg", "SQLite format 3"]] as const) {
    await panel.getByRole("button", { name: "Export" }).click();
    const got = page.waitForEvent("download", { timeout: 600_000 });
    await page.getByTestId("export-menu").getByRole("menuitem", { name: new RegExp(label) }).click();
    const d = await got;
    expect(d.suggestedFilename()).toMatch(new RegExp(`^sct-scenario-.+\\.${ext}$`));
    const bytes = readFileSync((await d.path())!);
    expect(bytes.length).toBeGreaterThan(500);
    expect(bytes.subarray(0, 32).toString("utf-8").startsWith(head)).toBe(true);
  }
  await panel.getByRole("button", { name: "Export" }).click();
  await page.getByTestId("export-menu").getByRole("menuitem", { name: /Link/ }).click();
  const link = await page.getByTestId("export-link").getByRole("textbox").inputValue({ timeout: 120_000 });
  expect(link).toContain("?link=");
  await page.goto(link);
  await idle(page);
  await expect(page.getByTestId("scenario-list")).toContainText("Fog");
  const v = await page.evaluate(() => { const m = (window as unknown as W).__sctMap; return [m.getCenter().lng, m.getCenter().lat, m.getZoom()]; });
  expect(v[0]).toBeCloseTo(23.35, 3);
  expect(v[1]).toBeCloseTo(42.68, 3);
  expect(v[2]).toBeCloseTo(13.4, 1);
  await page.screenshot({ path: "../board/shots/P8-13/a11.png" });
});

test("A12: switch to Bulgarian: no English text is left on screen", async ({ page }) => {
  const en = JSON.parse(readFileSync("src/i18n/en.json", "utf-8"));
  const bg = JSON.parse(readFileSync("src/i18n/bg.json", "utf-8"));
  const leaves = (o: Record<string, unknown>, p = ""): [string, string][] => Object.entries(o).flatMap(([k, v]) =>
    typeof v === "object" && v ? leaves(v as Record<string, unknown>, `${p}${k}.`) : [[`${p}${k}`, String(v)] as [string, string]]);
  const bgOf = new Map(leaves(bg));
  // English texts that differ in Bulgarian, without their {{params}}; short ones and names are left out
  const english = leaves(en).filter(([k, v]) => bgOf.get(k) !== v).map(([, v]) => v.split(/\{\{[^}]+\}\}/).map((x) => x.trim()))
    .flat().filter((x) => /[a-z]{3}/.test(x) && x.length >= 6);
  await start(page);
  await page.getByRole("navigation").getByRole("button", { name: /Settings/ }).click();
  await page.getByRole("radio", { name: /Български/ }).check();
  for (const screen of [/Карта/, /Източници/, /Настройки/]) {
    await page.getByRole("navigation").getByRole("button", { name: screen }).click();
    await page.waitForTimeout(1500);
    const text = await page.evaluate(() => document.body.innerText);
    const left = english.filter((x) => text.includes(x));
    expect(left, `English on screen ${screen}`).toEqual([]);
    expect(text).not.toMatch(/\b(the|and|with|of)\b/);                   // no stray English words either
  }
  await page.getByRole("navigation").getByRole("button", { name: /Карта/ }).click();
  await idle(page);
  await page.screenshot({ path: "../board/shots/P8-13/a12.png" });
});

test("A13: live: the 24-hour forecast line shows and an alert appears when it drops", async ({ page, request }) => {
  const runLive = async () => {
    const r = await request.post("/api/v1/processes/live/execution", { data: { inputs: {} } });
    expect(r.status()).toBe(201);
    const id = (await r.json()).job_id;
    await expect.poll(async () => (await (await request.get(`/api/v1/jobs/${id}`)).json()).status, { timeout: 600_000 }).toBe("done");
  };
  await runLive();
  // a week earlier, the ambulance coverage 12 hours from now was 20 points higher: the next run must alert
  const sql = "INSERT INTO live_kpi (run_at, at, service, kpi, value, condition, works, busy, data_version) "
    + "SELECT at - interval '7 days', at - interval '7 days', service, kpi, value + 20, 'clear', 0, 0, data_version FROM live_kpi "
    + "WHERE service = 'ambulance' AND run_at = (SELECT max(run_at) FROM live_kpi) AND at = (SELECT max(run_at) FROM live_kpi) + interval '12 hours' "
    + "ON CONFLICT DO NOTHING";
  execFileSync("docker", ["compose", "-f", "../docker-compose.yml", "exec", "-T", "db", "psql", "-U", "sct", "-d", DB, "-c", sql]);
  await runLive();
  await start(page, false);
  const block = page.getByTestId("live-block");
  await expect(block.getByTestId("live-chart")).toBeVisible();
  await expect(block.getByTestId("live-forecast")).toHaveCount(1);
  await expect(block.getByTestId("live-alert")).toContainText(/Ambulance coverage at \d\d:00 (today|tomorrow) drops to/);
  await expect(block.getByTestId("live-alert-mark")).toHaveCount(1);
  await page.screenshot({ path: "../board/shots/P8-13/a13.png" });
});
