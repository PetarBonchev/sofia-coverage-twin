// P6-08: incidents and the routes view (scenarios/view, core/logic/dispatch).
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map; __sctRoutes?: string };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.loaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
}
const px = (page: Page, lonlat: [number, number]) =>
  page.evaluate((ll) => { const m = (window as unknown as W).__sctMap; const p = m.project(ll); const r = m.getCanvas().getBoundingClientRect();
    return { x: r.left + p.x, y: r.top + p.y }; }, lonlat);

const INC: [number, number] = [23.3219, 42.6977];
const from = (lon: number, lat: number): [number, number][] => [[lon, lat], [(lon + INC[0]) / 2, lat], INC];
// the spec's example: A sends 2 fire crews (240 s), B sends 1 (400 s); C reaches in 520 s; D cannot reach
const fire = {
  assigned: [{ station: "A", crews: 2, arrival_s: 240, route: [1], line: from(23.30, 42.705) },
    { station: "B", crews: 1, arrival_s: 400, route: [2], line: from(23.345, 42.69) }],
  first_arrival_s: 240, full_arrival_s: 400, missing: 0,
  stations: [{ station: "A", time_s: 240, route: [1], line: from(23.30, 42.705), free_crews: 0 },
    { station: "B", time_s: 400, route: [2], line: from(23.345, 42.69), free_crews: 1 },
    { station: "C", time_s: 520, route: [3], line: from(23.31, 42.68), free_crews: 2 },
    { station: "D", time_s: null, route: [], line: [], free_crews: 1 }],
};
const none = { assigned: [], first_arrival_s: null, full_arrival_s: null, missing: 0, stations: [] };

async function mockDispatch(page: Page, result: (inputs: { scenario: { incidents: unknown[] } }) => unknown) {
  const asked: { scenario: { incidents: { location: number[]; ambulance: number; fire: number }[] } }[] = [];
  let last: unknown = null;
  await page.route("**/api/v1/processes/dispatch/execution", async (r) => {
    const inputs = (r.request().postDataJSON() as { inputs: (typeof asked)[number] }).inputs;
    asked.push(inputs);
    last = result(inputs);
    await r.fulfill({ status: 201, json: { job_id: "dsp", status: "queued", progress: 0, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/dsp", (r) => r.fulfill({ json: { job_id: "dsp", status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/dsp/results", (r) => r.fulfill({ json: last }));
  return asked;
}

test("place an incident; the routes view draws who goes, labelled; all stations shows the rest faded", async ({ page }) => {
  const asked = await mockDispatch(page, (i) => ({ data_version: "2026-12-11",
    dispatches: i.scenario.incidents.map((x, k) => ({ incident: k, location: x.location, ambulance: none, fire })) }));
  await page.goto("/");
  await idle(page);

  // place it: crews needed, then a click on the map
  await page.getByTestId("task-incident").click();
  const draft = page.getByTestId("incident-draft");                                  // the needs sit in the action bar
  for (let k = 0; k < 3; k++) await draft.getByRole("button", { name: "More: Fire crews needed" }).click();
  await draft.getByRole("button", { name: "Fewer: Ambulance crews needed" }).click();   // at least one crew: fire first
  const at = await px(page, INC);
  await page.mouse.click(at.x, at.y);
  const ring = page.locator('[data-incident="0"]');
  await expect(ring).toBeVisible();                                                     // rule 4: the ring motif
  await expect(ring.locator("svg circle")).toHaveCount(3);
  const list = page.getByTestId("scenario-list");
  await expect(list).toContainText("Incident");
  await expect(list).toContainText("0 ambulance · 3 fire");

  // the routes view
  await page.getByRole("button", { name: "View: Streets" }).click();
  await page.getByRole("listbox", { name: "View" }).getByRole("option", { name: /Routes/ }).click();
  await expect(page.getByRole("button", { name: "View: Routes", exact: true })).toBeVisible();   // both services: no second choice
  const box = page.getByTestId("routes-box");
  await expect(box).toContainText("Ambulance");                                         // legend (usability rule 14)
  await expect(box).toContainText("Fire");
  await expect.poll(() => asked.length).toBe(1);
  expect(asked[0].scenario.incidents[0]).toMatchObject({ ambulance: 0, fire: 3 });
  await page.waitForFunction(() => (window as unknown as W).__sctRoutes === "A,B");      // rule 1
  await expect(page.locator(".route-label:not(.faded)")).toHaveText(["2 crews · 4 min", "1 crew · 6 min"]);
  const colours = await page.evaluate(() => (window as unknown as W).__sctMap.getStyle().layers
    .filter((l) => l.id.startsWith("routes")).map((l) => [l.id, (l as { paint?: Record<string, unknown> }).paint?.["line-color"]]));
  expect(colours).toEqual([["routes-edge", "#FFFFFF"], ["routes", ["get", "colour"]]]);  // rule 3: thin white edge under
  await page.screenshot({ path: "../board/shots/P6-08/routes.png" });

  // rule 2: the other reachable stations, faded, with their arrival time; D cannot reach and is left out
  await box.getByLabel("All stations").check();
  await page.waitForFunction(() => (window as unknown as W).__sctRoutes === "C~,A,B");
  await expect(page.locator(".route-label.faded")).toHaveText(["8 min"]);

  // edit the incident: click it, more ambulance, then remove; the view goes empty
  await ring.click();
  const editor = page.getByTestId("incident-editor");
  await expect(editor).toContainText("Incident 1");
  await editor.getByRole("button", { name: "More: Ambulance crews needed" }).click();
  await expect(list).toContainText("1 ambulance · 3 fire");
  await expect.poll(() => asked.at(-1)?.scenario.incidents[0].ambulance).toBe(1);
  await editor.getByRole("button", { name: "Remove", exact: true }).click();
  await expect(ring).toHaveCount(0);
  await page.waitForFunction(() => (window as unknown as W).__sctRoutes === "");
});

// Real dispatch on Sofia. Opt in with SCT_E2E_DISPATCH_FILE (a dispatch result) and SCT_E2E_DISPATCH_AT (lon,lat).
test("real routes to an incident in Sofia", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_DISPATCH_FILE || !process.env.SCT_E2E_DISPATCH_AT, "needs a result file");
  const fs = await import("node:fs");
  const result = JSON.parse(fs.readFileSync(process.env.SCT_E2E_DISPATCH_FILE!, "utf-8"));
  const where = process.env.SCT_E2E_DISPATCH_AT!.split(",").map(Number) as [number, number];
  await mockDispatch(page, () => result);
  await page.goto("/");
  await idle(page);
  const list = page.getByTestId("scenario-list");
  await list.getByRole("button").first().click();
  await page.getByLabel("Date").fill("2026-12-14");
  await page.getByLabel("Hour").selectOption("08");
  await list.getByRole("button").first().click();
  await list.getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Clear" }).check();
  await list.getByRole("button", { name: /Clear/ }).click();
  await page.evaluate((c) => (window as unknown as W).__sctMap.jumpTo({ center: c, zoom: 12.4 }), where);
  await idle(page);
  await page.getByTestId("task-incident").click();
  const draft = page.getByTestId("incident-draft");
  await draft.getByRole("button", { name: "More: Ambulance crews needed" }).click();
  for (let k = 0; k < 3; k++) await draft.getByRole("button", { name: "More: Fire crews needed" }).click();
  const at = await px(page, where);
  await page.mouse.click(at.x, at.y);
  await page.getByRole("button", { name: "View: Streets" }).click();
  await page.getByRole("listbox", { name: "View" }).getByRole("option", { name: /Routes/ }).click();
  await page.getByTestId("routes-box").getByLabel("All stations").check();
  await page.waitForFunction(() => ((window as unknown as W).__sctRoutes ?? "").includes("~"), undefined, { timeout: 30_000 });
  await idle(page);
  await page.screenshot({ path: "../board/shots/P6-08/real-routes.png" });
});
