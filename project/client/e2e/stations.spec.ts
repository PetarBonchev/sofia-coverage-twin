// P6-06: add, move, remove stations and set crews (scenarios/data `stations`).
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map };
const STATIONS = { data_version: "2026-12-11", differences: [], stations: [
  { id: "a01", service: "ambulance", name: "Ambulance Centre", crews_list: 2, crews_total: 2, location: [23.3219, 42.6977], check: "matched" },
  { id: "f01", service: "fire", name: "Fire Station 1", crews_list: 3, crews_total: 3, location: [23.3, 42.69], check: "matched" },
] };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.loaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
}
const px = (page: Page, lonlat: [number, number]) =>
  page.evaluate((ll) => { const p = (window as unknown as W).__sctMap.project(ll); const r = (window as unknown as W).__sctMap.getCanvas().getBoundingClientRect();
    return { x: r.left + p.x, y: r.top + p.y }; }, lonlat);
const at = (page: Page, id: string) => page.locator(`[data-station="${id}"]`);

test("add, set crews, move and remove stations; each change is a row and goes to the server", async ({ page }) => {
  await page.route("**/api/v1/stations", (r) => r.fulfill({ json: STATIONS }));
  const asked: { stations: unknown[] }[] = [];
  await page.route("**/api/v1/processes/coverage/execution", async (r) => {
    asked.push((r.request().postDataJSON() as { inputs: { scenario: { stations: unknown[] } } }).inputs.scenario);
    await r.fulfill({ status: 201, json: { job_id: "cov", status: "queued", progress: 0, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/cov", (r) => r.fulfill({ json: { job_id: "cov", status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/cov/results", (r) => r.fulfill({ json: { data_version: "2026-12-11", street_time_s: { ambulance: {}, fire: {} } } }));
  const area = { ambulance: { reached_8: 41.2, reached_15: 77.5, avg_time_s: 640, p90_time_s: 1010 },
    fire: { reached_10: 70.4, buildings_10: 66.1, avg_time_s: 560, p90_time_s: 840 }, white_spot_people: 52000, people_present: 1e6, residents: 9e5 };
  await page.route("**/api/v1/processes/kpis/execution", (r) => r.fulfill({ status: 201, json: { job_id: "kpi", status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/kpi/results", (r) => r.fulfill({ json: { data_version: "2026-12-11", district_names: {},
    kpis: { city: area, districts: { 1: area }, headline: { ambulance: "reached_8", fire: "reached_10" } } } }));
  await page.goto("/");
  await idle(page);
  await expect(at(page, "a01")).toBeVisible();
  await expect(at(page, "f01")).toBeVisible();
  await page.getByRole("button", { name: "Run a scenario" }).click();
  await expect.poll(() => asked.length).toBe(1);
  const list = page.getByTestId("scenario-list");

  // add: service and crews, then a click on the map
  await page.getByTestId("task-mode").selectOption("stations");
  await page.getByRole("button", { name: "Station", exact: true }).click();
  const editor = page.getByTestId("station-editor");
  await editor.getByRole("radio", { name: "Fire" }).click();
  await editor.getByRole("button", { name: "More: Crews" }).click();
  const spot = await px(page, [23.335, 42.7]);
  await page.mouse.click(spot.x, spot.y);
  await expect(at(page, "new1")).toBeVisible();
  await expect(list).toContainText("New station");
  await expect(list).toContainText("Fire · 2 crews");
  await expect.poll(() => JSON.stringify(asked.at(-1)?.stations)).toContain('"action":"add"');
  expect((asked.at(-1)!.stations[0] as { service: string; crews: number })).toMatchObject({ service: "fire", crews: 2 });
  await expect(editor).toContainText("New station 1");                                // the new station is selected

  // set crews on a station from the list: Crews, then click it
  await page.getByTestId("task-mode").selectOption("stations");
  await page.getByRole("button", { name: "Crews", exact: true }).click();
  await at(page, "a01").click();
  await expect(editor).toContainText("Ambulance Centre");
  await editor.getByRole("button", { name: "More: Crews" }).click();
  await editor.getByRole("button", { name: "More: Busy" }).click();
  await expect(list).toContainText("Ambulance Centre · 3 crews, 1 busy");
  await expect.poll(() => JSON.stringify(asked.at(-1)?.stations)).toContain('{"action":"set_crews","id":"a01","crews":3,"busy":1}');

  // move: Move, then a click on the map
  const before = await at(page, "a01").boundingBox();
  await editor.getByRole("button", { name: "Move", exact: true }).click();
  const to = await px(page, [23.31, 42.705]);
  await page.mouse.click(to.x, to.y);
  await expect(list).toContainText("Station moved");
  const after = await at(page, "a01").boundingBox();
  expect(Math.abs(after!.x - before!.x) + Math.abs(after!.y - before!.y)).toBeGreaterThan(20);
  await page.screenshot({ path: "../board/shots/P6-06/editing.png" });

  // remove: the marker goes, its other changes give way to one remove
  await editor.getByRole("button", { name: "Remove", exact: true }).click();
  await expect(at(page, "a01")).toHaveCount(0);
  await expect(list).toContainText("Station removed");
  await expect(list).not.toContainText("Station moved");
  await expect(page.getByTestId("change-count")).toHaveText("2 changes");

  // undo brings it back; Esc cancels placing
  await page.keyboard.press("Control+z");
  await expect(at(page, "a01")).toBeVisible();
  await page.getByTestId("task-mode").selectOption("stations");
  await page.getByRole("button", { name: "Station", exact: true }).click();
  await expect(editor).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(editor).toBeHidden();
  await page.mouse.click(spot.x + 60, spot.y + 40);
  await expect(at(page, "new2")).toHaveCount(0);
});

// The real station list from the running server (read only).
test("the real stations of Sofia on the map", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_REAL_STATIONS, "needs the running server");
  await page.goto("/");
  await idle(page);
  await expect(page.locator(".station-marker").first()).toBeVisible();
  await page.evaluate(() => (window as unknown as W).__sctMap.jumpTo({ center: [23.33, 42.70], zoom: 11.3 }));
  await idle(page);
  await page.locator(".station-marker").first().click();
  await page.waitForTimeout(800);
  await page.screenshot({ path: "../board/shots/P6-06/stations.png" });
});
