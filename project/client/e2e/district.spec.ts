// P6-09: placing, rotating and connecting a future district (future-district/data).
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map; __sctDistrict?: string };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.loaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
}
const px = (page: Page, lonlat: [number, number]) =>
  page.evaluate((ll) => { const m = (window as unknown as W).__sctMap; const p = m.project(ll); const r = m.getCanvas().getBoundingClientRect();
    return { x: r.left + p.x, y: r.top + p.y }; }, lonlat);

const PRESETS = { type: "FeatureCollection", features: [
  { type: "Feature", id: "block_quarter", geometry: null, properties: { type: "block_quarter", residents: 3634, buildings: 98, area_m2: 250000, approximate: false } },
  { type: "Feature", id: "block_district", geometry: null, properties: { type: "block_district", residents: 10965.2, buildings: 447, area_m2: 1e6, approximate: true } },
  { type: "Feature", id: "park", geometry: null, properties: { type: "park", residents: 0, buildings: 0, area_m2: 250000, approximate: false } },
] };

/** The server's answer: a plus of roads in the square, 4 gates, the east one unconnected. */
function answer(additions: { location: [number, number] }[]) {
  const roads = [], gates = [], notices = [];
  for (const [i, a] of additions.entries()) {
    const [x, y] = a.location, d = 0.003;
    roads.push({ addition: i, road_type: "residential", link: false, line: [[x - d, y], [x + d, y]] },
      { addition: i, road_type: "residential", link: false, line: [[x, y - d], [x, y + d]] });
    for (const [k, [gx, gy]] of [[x - d, y], [x + d, y], [x, y + d], [x, y - d]].entries()) {
      const ok = k !== 1;
      gates.push({ addition: i, gate: k, lon: gx, lat: gy, connected: ok });
      if (ok) roads.push({ addition: i, road_type: "residential", link: true, line: [[gx, gy], [gx + (k === 0 ? -0.002 : 0), gy + (k === 2 ? 0.002 : k === 3 ? -0.002 : 0)]] });
      else notices.push({ code: "gate_unconnected", message_key: "notice.gate_unconnected", params: { addition: i, gate: k } });
    }
  }
  return { data_version: "2026-12-11", roads, gates, notices, buildings: [] };
}

async function mockDistrict(page: Page, presets: unknown, reply: (adds: { location: [number, number]; rotation: number }[]) => unknown,
  room = { built: 0 }) {
  const asked: { kind: string; type: string; location: [number, number]; rotation: number }[][] = [];
  let last: unknown = null;
  await page.route("**/api/v1/collections/presets/items*", (r) => r.fulfill({ json: presets }));
  await page.route("**/api/v1/district-space", (r) => r.fulfill({ json: { built_share: room.built, limit: 0.05, free: room.built <= 0.05 } }));
  await page.route("**/api/v1/processes/additions/execution", async (r) => {
    const adds = (r.request().postDataJSON() as { inputs: { scenario: { additions: (typeof asked)[number] } } }).inputs.scenario.additions;
    asked.push(adds);
    last = reply(adds);
    await r.fulfill({ status: 201, json: { job_id: "add", status: "queued", progress: 0, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/add", (r) => r.fulfill({ json: { job_id: "add", status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/add/results", (r) => r.fulfill({ json: last }));
  return asked;
}

test("choose a preset, turn it, place it; its gates connect; turn, move and remove it", async ({ page }) => {
  const room = { built: 0 };
  const asked = await mockDistrict(page, PRESETS, answer, room);
  await page.goto("/");
  await idle(page);
  await page.getByTestId("task-district").click();
  await page.getByRole("button", { name: "District", exact: true }).click();
  const picker = page.getByTestId("district-picker");
  const options = picker.getByRole("option");
  await expect(options).toHaveCount(3);
  await expect(options.nth(0)).toContainText("Block district");                         // table order
  await expect(options.nth(0)).toContainText("10,965 residents · 447 buildings · 1,000 m square");   // rule 4
  await expect(options.nth(0)).not.toContainText("closest match");
  await options.filter({ hasText: "Block quarter" }).click();

  const editor = page.getByTestId("district-editor");
  await editor.getByRole("button", { name: "Turn right" }).click();
  await editor.getByRole("button", { name: "Turn right" }).click();
  await expect(editor.getByRole("group", { name: "Rotation" })).toContainText("30°");
  const at: [number, number] = [23.3219, 42.6977];
  const p = await px(page, at);
  await page.mouse.move(p.x - 40, p.y - 40);
  await page.mouse.move(p.x, p.y);
  await expect.poll(() => page.evaluate(() => (window as unknown as { __sctGhost?: number }).__sctGhost)).toBe(1);   // the square follows the pointer
  await page.mouse.click(p.x, p.y);

  await expect.poll(() => asked.length).toBe(1);
  expect(asked[0][0]).toMatchObject({ kind: "preset", type: "block_quarter", rotation: 30 });
  expect(Math.abs(asked[0][0].location[0] - at[0])).toBeLessThan(0.0005);
  const list = page.getByTestId("scenario-list");
  await expect(list).toContainText("Block quarter");
  await page.waitForFunction(() => (window as unknown as W).__sctDistrict === "1|3|1");   // 3 access roads, 1 gate left
  // placed, it does not open: no gates, no legend, and the placing box counts what is missing
  await expect(page.getByTestId("district-legend")).toHaveCount(0);
  await expect(page.getByTestId("district-last")).toHaveText("Last placed: 1 of 4 gates not connected");
  await page.mouse.click(p.x, p.y);                                                    // a click on it opens it
  await expect(page.getByTestId("district-legend")).toBeVisible();                     // usability rule 14
  const summary = page.getByTestId("district-notices").locator("summary");
  await expect(summary).toHaveText("1 of 4 gates not connected");
  await summary.click();
  await expect(page.getByTestId("district-notices").locator("li")).toHaveText("Gate 2 has no street within reach and stays unconnected.");
  await page.screenshot({ path: "../board/shots/P6-09/placed.png" });

  // turn the placed one: the server is asked again
  await editor.getByRole("button", { name: "Turn left" }).click();
  await expect.poll(() => asked.at(-1)?.[0].rotation).toBe(15);
  // move it
  await idle(page);
  await editor.getByRole("button", { name: "Move", exact: true }).click();
  await expect(editor.getByRole("button", { name: "Move", exact: true })).toHaveAttribute("aria-pressed", "true");
  await page.mouse.move(p.x + 100, p.y - 60);
  await page.mouse.click(p.x + 100, p.y - 60);
  await expect.poll(() => asked.at(-1)?.[0].location[1]).toBeGreaterThan(at[1] + 0.0003);   // moved north-east
  expect(asked.at(-1)?.[0].location[0]).toBeGreaterThan(at[0] + 0.0003);
  // remove it
  await page.getByTestId("district-editor").getByRole("button", { name: "Remove", exact: true }).click();
  await expect(page.getByTestId("change-count")).toHaveText("0 changes");
  await page.waitForFunction(() => (window as unknown as W).__sctDistrict?.startsWith("0|"));

  // the layout chosen stays: the action shows it, the picker marks it and placing goes on with it
  const bar = page.getByTestId("action-bar");
  await expect(bar.getByRole("button", { name: "District" })).toContainText("Block quarter");
  await expect(page.getByTestId("district-editor")).toContainText("Block quarter");
  await expect(page.getByTestId("district-editor").getByRole("group", { name: "Rotation" })).toContainText("30°");   // turning a placed one leaves the layout as chosen
  // a built-up place is refused
  room.built = 0.3;
  await page.mouse.click(p.x, p.y);
  await expect(page.getByTestId("district-refused")).toHaveText("No room here: 30 % of the square is built up (at most 5 %).");
  await expect(page.getByTestId("change-count")).toHaveText("0 changes");
  room.built = 0.01;
  await page.mouse.click(p.x, p.y);
  await expect(page.getByTestId("change-count")).toHaveText("1 change");
  await bar.getByRole("button", { name: "District" }).click();
  await expect(picker.getByRole("option", { selected: true })).toContainText("Block quarter");
});

// F2: clicks queue; a slow server never makes the next one wait.
test("several districts in a row while the server is slow", async ({ page }) => {
  const room = { built: 0 };
  const asked = await mockDistrict(page, PRESETS, answer, room);
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  await page.route("**/api/v1/district-space", async (r) => {
    await held;
    const west = (r.request().postDataJSON() as { ring: [number, number][] }).ring[0][0] < 23.30;   // the first is refused
    await r.fulfill({ json: { built_share: west ? 0.3 : 0, limit: 0.05, free: !west } });
  });
  await page.goto("/");
  await idle(page);
  await page.getByTestId("task-district").click();
  await page.getByRole("button", { name: "District", exact: true }).click();
  await page.getByTestId("district-picker").getByRole("option").filter({ hasText: "Block quarter" }).click();
  const zoom = () => page.evaluate(() => (window as unknown as W).__sctMap.getZoom());
  const before = await zoom();
  const spots: [number, number][] = [[23.295, 42.70], [23.315, 42.70], [23.335, 42.70], [23.315, 42.685]];
  for (const at of spots) { const p = await px(page, at); await page.mouse.click(p.x, p.y); }
  const again = await px(page, spots[3]);
  await page.mouse.click(again.x, again.y);                                             // a double click places one
  await expect(page.locator(".district-loading")).toHaveCount(4);                       // all four show before any answer
  await expect(page.getByTestId("change-count")).toHaveText("0 changes");
  release();
  await expect(page.getByTestId("change-count")).toHaveText("3 changes");
  await expect(page.getByTestId("district-refused")).toBeVisible();
  await page.waitForFunction(() => (window as unknown as W).__sctDistrict === "3|9|3");
  await expect(page.locator(".district-loading")).toHaveCount(0);
  expect(asked.at(-1)!.map((a) => Math.round(a.location[0] * 1000) / 1000)).toEqual([23.315, 23.335, 23.315]);   // click order
  expect(await zoom()).toBe(before);                                                    // the map stays put
  await page.screenshot({ path: "../board/shots/F2/several.png" });
  await page.getByRole("button", { name: /Undo/ }).click();                             // each is its own step
  await expect(page.getByTestId("change-count")).toHaveText("2 changes");
});

// A real preset of Sofia placed where one of its gates finds no street. Opt in with SCT_E2E_PRESETS_FILE,
// SCT_E2E_DISTRICT_FILE (the additions job's answer) and SCT_E2E_DISTRICT_AT (lon,lat).
test("a real block quarter placed and connected", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_PRESETS_FILE || !process.env.SCT_E2E_DISTRICT_FILE || !process.env.SCT_E2E_DISTRICT_AT, "needs result files");
  const fs = await import("node:fs");
  const read = (f: string) => JSON.parse(fs.readFileSync(f, "utf-8"));
  const result = read(process.env.SCT_E2E_DISTRICT_FILE!);
  const at = process.env.SCT_E2E_DISTRICT_AT!.split(",").map(Number) as [number, number];
  await mockDistrict(page, read(process.env.SCT_E2E_PRESETS_FILE!), () => result);
  await page.goto("/");
  await idle(page);
  await page.evaluate((c) => (window as unknown as W).__sctMap.jumpTo({ center: c, zoom: 14.6 }), at);
  await idle(page);
  await page.getByTestId("task-district").click();
  await page.getByRole("button", { name: "District", exact: true }).click();
  await page.getByTestId("district-picker").getByRole("option").filter({ hasText: "Block quarter" }).click();
  const p = await px(page, at);
  await page.mouse.move(p.x, p.y);
  await page.mouse.click(p.x, p.y);
  await page.waitForFunction(() => /^1\|\d+\|1$/.test((window as unknown as W).__sctDistrict ?? ""), undefined, { timeout: 30_000 });
  await idle(page);
  await page.screenshot({ path: "../board/shots/P6-09/real-placed.png" });
});
