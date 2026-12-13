// P6-12: each export downloads (export/logic); a link is shown and opening it brings back the scenario,
// its data version and the view (rules 3-4).
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.loaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
}

const FILES = { pdf: ["application/pdf", "%PDF-1.7 test"], csv: ["text/csv; charset=utf-8", "﻿district,reached_8\ncity,13.8\n"],
  gpkg: ["application/geopackage+sqlite3", "SQLite format 3\u0000"] } as const;

async function mockExport(page: Page) {
  const asked: Record<string, unknown>[] = [];
  let last: Record<string, unknown> = {};
  await page.route("**/api/v1/processes/export/execution", async (r) => {
    const inputs = (r.request().postDataJSON() as { inputs: Record<string, unknown> }).inputs;
    asked.push(inputs);
    const fmt = inputs.format as keyof typeof FILES | "link";
    const content = inputs.content as string;
    last = fmt === "link" ? { format: "link", url: `http://localhost:5173/?link=abc${asked.length}` }
      // Chromium cancels downloads fulfilled through a route, so the file is served as a data URL here
      : { format: fmt, content, filename: `sct-${content}-2026-12-11.${fmt}`, content_type: FILES[fmt][0],
        file: `data:${FILES[fmt][0].split(";")[0]};base64,${Buffer.from(FILES[fmt][1], "utf-8").toString("base64")}` };
    await r.fulfill({ status: 201, json: { job_id: "exp", status: "queued", progress: 0, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/exp", (r) => r.fulfill({ json: { job_id: "exp", status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/exp/results", (r) => r.fulfill({ json: last }));
  return asked;
}

test("the scenario as a PDF report, a CSV and a GeoPackage downloads; a link is shown to copy", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const asked = await mockExport(page);
  await page.goto("/");
  await idle(page);
  const panel = page.getByTestId("results-panel");
  for (const [fmt, label] of [["pdf", "PDF report"], ["csv", "CSV"], ["gpkg", "GeoPackage"]] as const) {
    await panel.getByRole("button", { name: "Export" }).click();
    const menu = page.getByTestId("export-menu");
    await expect(menu).toContainText("This scenario");
    const got = page.waitForEvent("download");
    await menu.getByRole("menuitem", { name: new RegExp(label) }).click();
    const d = await got;
    expect(d.suggestedFilename()).toBe(`sct-scenario-2026-12-11.${fmt}`);
    const body = await (await d.createReadStream()).toArray();
    expect(Buffer.concat(body).toString("utf-8")).toBe(FILES[fmt][1]);
    await expect(menu).toHaveCount(0);                                            // the menu closes once it downloads
  }
  expect(asked.map((x) => x.format)).toEqual(["pdf", "csv", "gpkg"]);
  expect(asked[1]).toMatchObject({ content: "scenario", lang: "en", scenario: { weather: "live" }, view: { layer: "streets", service: "ambulance" } });
  expect((asked[1].view as { center: number[] }).center).toHaveLength(2);
  expect(typeof asked[0].map_png).toBe("string");                                 // rule 1.3: the map as on screen
  const colours = await page.evaluate(async (b64) => {                             // not a blank canvas
    const img = new Image();
    img.src = `data:image/png;base64,${b64}`;
    await img.decode();
    const c = document.createElement("canvas");
    c.width = img.width; c.height = img.height;
    const g = c.getContext("2d")!;
    g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data;
    const seen = new Set<number>();
    for (let i = 0; i < d.length; i += 4 * 97) seen.add((d[i] << 16) | (d[i + 1] << 8) | d[i + 2]);
    return seen.size;
  }, asked[0].map_png as string);
  expect(colours).toBeGreaterThan(20);
  expect(asked[1].map_png).toBeUndefined();

  await panel.getByRole("button", { name: "Export" }).click();
  await page.getByTestId("export-menu").getByRole("menuitem", { name: /Link/ }).click();
  const link = page.getByTestId("export-link");
  await expect(link.getByRole("textbox")).toHaveValue("http://localhost:5173/?link=abc4");
  expect(asked[3].app_url).toBe(new URL("/", page.url()).toString());                // links open this app
  await link.getByRole("button", { name: "Copy" }).click();
  await expect(link.getByRole("button", { name: "Copied" })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("http://localhost:5173/?link=abc4");
  await page.screenshot({ path: "../board/shots/P6-12/menu.png" });
});

test("what is on screen is exported: a comparison sends both sides", async ({ page }) => {
  const asked = await mockExport(page);
  await page.route("**/api/v1/processes/compare/execution", (r) =>
    r.fulfill({ status: 201, json: { job_id: "cmp", status: "queued", progress: 0, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/cmp", (r) => r.fulfill({ json: { job_id: "cmp", status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/cmp/results", (r) => r.fulfill({ json: { data_version: "2026-12-11", headline: { ambulance: "reached_8", fire: "reached_10" },
    kpis: { city: { ambulance: {}, fire: {} }, districts: {} }, street_diff_s: { ambulance: {}, fire: {} },
    white_spots: { entered: [], left: [], entered_people: 0, left_people: 0 } } }));
  await page.goto("/");
  await idle(page);
  const panel = page.getByTestId("results-panel");
  await panel.getByRole("button", { name: "Compare" }).click();
  await expect(page.getByTestId("compare-kpis")).toBeVisible();
  await panel.getByRole("button", { name: "Export" }).click();
  await expect(page.getByTestId("export-menu")).toContainText("This comparison");
  const got = page.waitForEvent("download");
  await page.getByTestId("export-menu").getByRole("menuitem", { name: /CSV/ }).click();
  expect((await got).suggestedFilename()).toBe("sct-compare-2026-12-11.csv");
  expect(asked[0]).toMatchObject({ format: "csv", content: "compare", b: { reference: "now" } });
  expect((asked[0].a as { scenario: unknown }).scenario).toBeTruthy();
});

/** A link as the server makes it (reading P3-05). */
async function makeToken(page: Page, payload: unknown): Promise<string> {
  return page.evaluate(async (p) => {
    const s = new Blob([JSON.stringify(p)]).stream().pipeThrough(new CompressionStream("deflate"));
    const b = new Uint8Array(await new Response(s).arrayBuffer());
    return btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }, payload);
}

test("rule 4: opening a link shows its scenario with its data version and view", async ({ page }) => {
  const submitted: Record<string, unknown>[] = [];
  // Every job of this test stays in the browser: a real job for the link's version (not in the test
  // database) would make the worker download that day's OSM data and block it for minutes.
  await page.route("**/api/v1/processes/*/execution", (r) =>
    r.fulfill({ status: 201, json: { job_id: "other", status: "queued", progress: 0, data_version: "2026-12-01" } }));
  await page.route("**/api/v1/jobs/other", (r) => r.fulfill({ json: { job_id: "other", status: "running", progress: 0, data_version: "2026-12-01" } }));
  await page.route("**/api/v1/processes/coverage/execution", async (r) => {
    submitted.push((r.request().postDataJSON() as { inputs: Record<string, unknown> }).inputs);
    await r.fulfill({ status: 201, json: { job_id: "cov", status: "queued", progress: 0, data_version: "2026-12-01" } });
  });
  await page.route("**/api/v1/jobs/cov", (r) => r.fulfill({ json: { job_id: "cov", status: "done", progress: 1, data_version: "2026-12-01" } }));
  await page.route("**/api/v1/jobs/cov/results", (r) => r.fulfill({ json: { data_version: "2026-12-01", street_time_s: { ambulance: {}, fire: {} } } }));
  await page.goto("/");
  const token = await makeToken(page, { v: 1, data_version: "2026-12-01",
    scenario: { time: "2026-12-14T08:00:00+02:00", holiday: false, weather: "snow", works: [], stations: [], additions: [], parameters: {},
      incidents: [{ location: [23.33, 42.69], ambulance: 2, fire: 1 }] },
    view: { center: [23.35, 42.66], zoom: 14.2, bearing: 0, pitch: 0, layer: "streets", service: "fire" } });
  await page.goto(`/?link=${token}`);
  await idle(page);
  const list = page.getByTestId("scenario-list");
  await expect(list).toContainText("Snow");
  await expect(list).toContainText("Incident");
  await expect(page.getByTestId("change-count")).toHaveText("1 change");
  await expect(page.getByTestId("view-dropdown").locator(".dropdown-button")).toContainText("Fire");
  const view = await page.evaluate(() => { const m = (window as unknown as W).__sctMap; return [m.getCenter().lng, m.getCenter().lat, m.getZoom()]; });
  expect(view[0]).toBeCloseTo(23.35, 3);
  expect(view[1]).toBeCloseTo(42.66, 3);
  expect(view[2]).toBeCloseTo(14.2, 1);
  expect(page.url()).not.toContain("link=");                                         // a reload does not open it again
  await page.getByRole("button", { name: "Run a scenario" }).click();
  await expect.poll(() => submitted.length).toBeGreaterThan(0);
  expect(submitted[0].data_version).toBe("2026-12-01");                             // the link's data version
  await page.screenshot({ path: "../board/shots/P6-12/opened-link.png" });

  await page.goto("/?link=broken");
  await expect(page.getByTestId("link-error")).toContainText("could not be opened");
});
