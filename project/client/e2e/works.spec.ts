// P6-07: works on streets (scenarios/data `works`, core/logic/travel-time/works).
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.isSourceLoaded("streets") && m.areTilesLoaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
}

/** A street on screen that has both directions: its two ids and a point on it in page pixels. */
async function aStreet(page: Page, near?: [number, number]) {
  return page.evaluate((near) => {
    const m = (window as unknown as W).__sctMap;
    const r = m.getCanvas().getBoundingClientRect();
    const feats = m.queryRenderedFeatures(undefined, { layers: ["streets"] });
    const key = (f: typeof feats[number]) => `${f.properties.from_node}-${f.properties.to_node}`;
    const byKey = new Map(feats.map((f) => [key(f), f]));
    const c = near ? m.project(near) : { x: r.width / 2, y: r.height / 2 };
    let best: { id: number; rev: number; x: number; y: number; d: number } | null = null;
    for (const f of feats) {
      if (f.geometry.type !== "LineString" || f.properties.road_type === "service") continue;
      const back = byKey.get(`${f.properties.to_node}-${f.properties.from_node}`);
      if (!back) continue;
      const cs = f.geometry.coordinates as [number, number][];
      if (cs.length < 2) continue;
      const a = m.project(cs[0]), b = m.project(cs[cs.length - 1]);
      if (Math.hypot(a.x - b.x, a.y - b.y) < 40) continue;                       // long enough to click
      const p = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
      const hits = m.queryRenderedFeatures([p.x, p.y], { layers: ["streets"] });
      if (!hits.some((h) => h.id === f.id)) continue;
      const d = Math.hypot(p.x - c.x, p.y - c.y);
      if (!best || d < best.d) best = { id: Number(f.id), rev: Number(back.id), x: r.left + p.x, y: r.top + p.y, d };
    }
    return best;
  }, near);
}

async function mockRun(page: Page) {
  const asked: { works: { segment: number; state: string; direction: string }[] }[] = [];
  await page.route("**/api/v1/processes/coverage/execution", async (r) => {
    asked.push((r.request().postDataJSON() as { inputs: { scenario: (typeof asked)[number] } }).inputs.scenario);
    await r.fulfill({ status: 201, json: { job_id: "cov", status: "queued", progress: 0, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/cov", (r) => r.fulfill({ json: { job_id: "cov", status: "done", progress: 1, data_version: "2026-12-11" } }));
  const area = { ambulance: { reached_8: 41.2, reached_15: 77.5, avg_time_s: 640, p90_time_s: 1010 },
    fire: { reached_10: 70.4, buildings_10: 66.1, avg_time_s: 560, p90_time_s: 840 }, white_spot_people: 52000, people_present: 1e6, residents: 9e5 };
  await page.route("**/api/v1/processes/kpis/execution", (r) => r.fulfill({ status: 201, json: { job_id: "kpi", status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/kpi/results", (r) => r.fulfill({ json: { data_version: "2026-12-11", district_names: {},
    kpis: { city: area, districts: { 1: area }, headline: { ambulance: "reached_8", fire: "reached_10" } } } }));
  return asked;
}

test("mark works on a street: closed in both directions, then partly closed in one; remove; Esc stops", async ({ page }) => {
  const asked = await mockRun(page);
  await page.route("**/api/v1/jobs/cov/results", (r) => r.fulfill({ json: { data_version: "2026-12-11", street_time_s: { ambulance: {}, fire: {} } } }));
  await page.goto("/");
  await idle(page);
  await page.evaluate(() => (window as unknown as W).__sctMap.jumpTo({ zoom: 15.5 }));
  await idle(page);
  const s = (await aStreet(page))!;
  expect(s).not.toBeNull();
  await page.getByRole("button", { name: "Run a scenario" }).click();
  await expect.poll(() => asked.length).toBe(1);

  // the Works task always picks: a click closes the street (closed, both directions by default)
  await page.getByTestId("task-works").click();
  await page.mouse.click(s.x, s.y);
  const state = page.getByTestId("works-state"), direction = page.getByTestId("works-direction");
  await expect(state).toHaveAccessibleName("Works: Closed");
  const list = page.getByTestId("scenario-list");
  await expect(list).toContainText("Works");
  await expect(list).toContainText(/Segment \d+, closed/);
  await expect(page.getByTestId("works-legend")).toBeVisible();                       // usability rule 14
  await expect.poll(() => asked.at(-1)?.works).toEqual([{ segment: expect.any(Number), state: "full", direction: "both" }]);
  const first = asked.at(-1)!.works[0].segment;
  expect([s.id, s.rev]).toContain(first);
  // both directions are drawn
  const drawn = () => page.evaluate(() => {
    const m = (window as unknown as W).__sctMap;
    return m.getLayer("works-full-both") ? JSON.stringify(m.getFilter("works-full-both")) : "";
  });
  await expect.poll(drawn).toContain(String(s.id));
  await expect.poll(drawn).toContain(String(s.rev));
  await expect(page.getByTestId("headline-ambulance")).toBeVisible();
  await page.screenshot({ path: "../board/shots/P6-07/closed.png" });

  // the buttons move to the next value: partly closed, then one direction
  await state.click();
  await expect(state).toHaveAccessibleName("Works: Partly closed");
  await direction.click();
  await direction.click();
  await expect(direction).toHaveAccessibleName(/Direction: Towards/);
  await expect(list).toContainText(/partly closed/);
  await expect.poll(() => asked.at(-1)?.works[0]).toMatchObject({ state: "partial", direction: "one" });
  expect([s.id, s.rev]).toContain(asked.at(-1)!.works[0].segment);

  // a second click on the same street opens it again
  await page.mouse.click(s.x, s.y);
  await expect(page.getByTestId("change-count")).toHaveText("0 changes");
  await expect(page.getByTestId("works-legend")).toBeHidden();
  // the next street closed takes the last choices: partly closed, one direction
  await page.mouse.click(s.x, s.y);
  await expect.poll(() => asked.at(-1)?.works[0]).toMatchObject({ state: "partial", direction: "one" });

  // F3: right click, Esc and the X put the tool down: normal mouse, nothing chosen, a click inspects
  const cursor = () => page.evaluate(() => (window as unknown as W).__sctMap.getCanvas().style.cursor);
  const count = page.getByTestId("change-count");
  const down = page.getByRole("button", { name: /Put the tool down/ }), up = page.getByRole("button", { name: "Take the tool up again" });
  expect(await cursor()).toBe("crosshair");
  await page.mouse.click(s.x, s.y, { button: "right" });
  expect(await cursor()).toBe("");
  await expect(down).toHaveCount(0);
  await page.mouse.click(s.x, s.y);
  await expect(count).toHaveText("1 change");                                          // the street stays closed
  await expect(page.getByTestId("place-popup")).toBeVisible();
  await up.click();
  expect(await cursor()).toBe("crosshair");
  await page.keyboard.press("Escape");
  expect(await cursor()).toBe("");
  await state.click();                                                                 // a choice takes it up again
  expect(await cursor()).toBe("crosshair");
  await down.click();
  expect(await cursor()).toBe("");
  await page.getByTestId("task-works").click();                                        // and so does the task
  expect(await cursor()).toBe("crosshair");
  await page.mouse.move(s.x, s.y);                                                     // a right drag turns the map and keeps the tool
  await page.mouse.down({ button: "right" });
  await page.mouse.move(s.x + 80, s.y + 10, { steps: 5 });
  await page.mouse.up({ button: "right" });
  expect(await cursor()).toBe("crosshair");
  await page.screenshot({ path: "../board/shots/F3/in-hand.png" });
});

// A real coverage run with works on a main street. Opt in with SCT_E2E_WORKS_FILE (the coverage result)
// and SCT_E2E_WORKS_AT (lon,lat of the street).
test("real coverage with a main street closed", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_WORKS_FILE || !process.env.SCT_E2E_WORKS_AT, "needs a result file");
  const fs = await import("node:fs");
  const at = process.env.SCT_E2E_WORKS_AT!.split(",").map(Number) as [number, number];
  const result = JSON.parse(fs.readFileSync(process.env.SCT_E2E_WORKS_FILE!, "utf-8"));
  const asked = await mockRun(page);
  await page.route("**/api/v1/jobs/cov/results", (r) => r.fulfill({ json: result }));
  if (process.env.SCT_E2E_WORKS_KPIS) {
    const kpis = JSON.parse(fs.readFileSync(process.env.SCT_E2E_WORKS_KPIS, "utf-8"));
    await page.route("**/api/v1/jobs/kpi/results", (r) => r.fulfill({ json: kpis }));
  }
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
  await page.evaluate((c) => (window as unknown as W).__sctMap.jumpTo({ center: c, zoom: 16 }), at);
  await idle(page);
  const s = (await aStreet(page, at))!;
  await page.getByTestId("task-works").click();
  await page.mouse.click(s.x, s.y);
  await expect(list).toContainText(/Segment \d+, closed/);
  console.log("works on", JSON.stringify(s));
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => (window as unknown as { __sctPainted?: string }).__sctPainted?.includes("|ambulance|"), undefined, { timeout: 30_000 });
  await page.evaluate((c) => (window as unknown as W).__sctMap.jumpTo({ center: c, zoom: 13.5 }), at);
  await idle(page);
  await expect(page.getByTestId("headline-ambulance")).toBeVisible();
  await page.screenshot({ path: "../board/shots/P6-07/real-closed.png" });
  // the street clicked is the one the result was computed for (either of its directions)
  const want = Number(process.env.SCT_E2E_WORKS_SEGMENT);
  if (want) expect([s.id, s.rev]).toContain(want);
});
