// P6-10: a recommendation runs and shows the chosen points and their real spots (recommend/logic).
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.loaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
}

const cell = (a: number, b: number, better: string) => ({ a, b, diff: Math.round((a - b) * 10) / 10, better });
const ANSWER = {
  data_version: "2026-12-11", service: "ambulance", mode: "add", k: 2, optimal: true, headline: "reached_8",
  stations: [
    { ideal_point: 101, location: [23.285, 42.705], moves: null, gain: 4.2,
      spots: [{ id: "w1", kind: "parking", location: [23.2885, 42.7062], distance_m: 320, gain: 3.9 },
        { id: "w2", kind: "free_land", location: [23.281, 42.702], distance_m: 470, gain: 3.1 }], no_spot: false },
    { ideal_point: 202, location: [23.37, 42.665], moves: null, gain: 2.6, spots: [], no_spot: true },
  ],
  before: { reached_8: 41.3, white_spot_people: 82000 }, after: { reached_8: 48.1, white_spot_people: 61500 },
  after_spots: { reached_8: 47.4, white_spot_people: 63200 }, optimiser_value: 48.6,
  scenario_after: { time: "2026-12-14T08:00:00+02:00", holiday: false, weather: "clear", works: [], additions: [], incidents: [], parameters: {},
    stations: [{ action: "add", service: "ambulance", location: [23.285, 42.705], crews: 1 }, { action: "add", service: "ambulance", location: [23.37, 42.665], crews: 1 }] },
  scenario_after_spots: { time: "2026-12-14T08:00:00+02:00", holiday: false, weather: "clear", works: [], additions: [], incidents: [], parameters: {},
    stations: [{ action: "add", service: "ambulance", location: [23.2885, 42.7062], crews: 1 }, { action: "add", service: "ambulance", location: [23.37, 42.665], crews: 1 }] },
  gain_order: [{ station: 0, people: 18000, white_spot_removed: 12000 }, { station: 1, people: 9400, white_spot_removed: 8500 }],
  runner_ups: [{ ideal_point: 303, location: [23.33, 42.64], people: 8100, instead_of: 202, instead_of_people: 9400 }],
  kpis: { city: { ambulance: { reached_8: cell(48.1, 41.3, "better"), avg_time_s: cell(452, 498, "better") },
    fire: {}, white_spot_people: cell(61500, 82000, "better") }, districts: {} },
  text: {
    stations: [
      { message_key: "recommend.text.station_spot", params: { place: "Lyulin", district_id: 3, people: 18000, minutes: "8", white_spot_removed: 12000, service: "ambulance", spot_kind: "parking", spot_distance_m: 320 } },
      { message_key: "recommend.text.station_no_spot", params: { place: null, district_id: 17, people: 9400, minutes: "8", white_spot_removed: 8500, service: "ambulance" } },
    ],
    summary: { message_key: "recommend.text.summary", params: { stations: 2, people: 27400, white_spot_removed: 20500, white_spot_cut_share: 0.25, t1_target_share: 0.2, t1_met: true } },
  },
};

async function mockRecommend(page: Page, answer: unknown) {
  const asked: Record<string, unknown>[] = [];
  let polls = 0;
  await page.route("**/api/v1/processes/recommend/execution", async (r) => {
    asked.push((r.request().postDataJSON() as { inputs: Record<string, unknown> }).inputs);
    polls = 0;
    await r.fulfill({ status: 201, json: { job_id: "rec", status: "queued", progress: 0, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/rec", (r) => {
    polls++;
    const done = polls > 3;
    return r.fulfill({ json: { job_id: "rec", status: done ? "done" : "running", progress: done ? 1 : 0.6, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/rec/results", (r) => r.fulfill({ json: answer }));
  return asked;
}

test("ask for two new ambulance stations; see the points, their real spots and why; use the real spots", async ({ page }) => {
  const asked = await mockRecommend(page, ANSWER);
  await page.goto("/");
  await idle(page);
  await page.getByTestId("task-recommend").click();
  await page.getByRole("button", { name: "Recommend", exact: true }).click();
  const form = page.getByTestId("recommend-form");
  await expect(form.getByRole("group", { name: "Stations to add" })).toContainText("2");      // Input defaults
  await form.getByLabel("Mode").selectOption("redesign");
  await expect(form.getByRole("group", { name: "Stations to add" })).toHaveCount(0);           // k is not used in redesign
  await form.getByLabel("Mode").selectOption("add");
  await form.getByRole("button", { name: "Recommend", exact: true }).click();
  await expect(form.getByTestId("recommend-progress")).toContainText("Computing… 60%");
  await expect.poll(() => asked.length).toBe(1);
  expect(asked[0]).toMatchObject({ service: "ambulance", mode: "add", k: 2, new_crews: 1 });

  const panel = page.getByTestId("recommend-panel");
  await expect(panel).toBeVisible();
  await expect(form).toHaveCount(0);
  await expect(page.getByTestId("recommend-summary")).toContainText("add 27,400 people within reach and remove 20,500 from white spots");
  await expect(page.getByTestId("recommend-summary")).toContainText("achieved cut 25.0%");
  await expect(page.getByTestId("recommend-summary")).toContainText("Target T1 met.");
  const ba = page.getByTestId("recommend-before-after");
  await expect(ba).toContainText("41.3%");
  await expect(ba).toContainText("48.1%");
  await expect(ba).toContainText("47.4%");                                                     // with the best real spots
  const first = page.getByTestId("recommend-station-0");
  await expect(first).toContainText("+18,000 people");
  await expect(first).toContainText("A station in Lyulin adds 18,000 people within 8 min");
  await expect(first).toContainText("the best real spot is a parking lot 320 m away");
  await expect(first.locator(".recommend-spots li")).toHaveCount(2);                           // rule 4: best first
  await expect(first.locator(".recommend-spots li").first()).toContainText("1a");
  await expect(page.getByTestId("recommend-station-1")).toContainText("there is no real spot within reach");   // rule 5
  await expect(page.getByTestId("recommend-station-1")).toContainText("A station in District 17");
  await expect(page.getByTestId("recommend-runner-ups")).toContainText("+8,100 people, instead of station 2 (+9,400)");   // rule 8

  // on the map: two numbered points, the real spots of the first
  await expect(page.locator(".recommend-point[data-recommend]")).toHaveCount(2);
  await expect(page.locator(".recommend-spot[data-spot]")).toHaveCount(2);
  await page.evaluate(() => (window as unknown as W).__sctMap.jumpTo({ center: [23.3, 42.685], zoom: 12 }));
  await idle(page);
  await page.screenshot({ path: "../board/shots/P6-10/recommendation.png" });

  // clicking a point on the map chooses its card
  await page.locator('.recommend-point[data-recommend="1"]').click();
  await expect(page.getByTestId("recommend-station-1")).toHaveClass(/selected/);

  // use the best real spots: they become station changes and the recommendation closes
  await panel.getByRole("button", { name: "Use best real spots" }).click();
  await expect(page.getByTestId("change-count")).toHaveText("2 changes");
  await expect(page.getByTestId("scenario-list")).toContainText("New station · from Recommend");   // marked as the recommendation's
  await expect(page.getByTestId("recommend-panel")).toHaveCount(0);
  await expect(page.locator(".recommend-point[data-recommend]")).toHaveCount(0);
});

test("an edit after the answer marks it out of date; Esc closes the form", async ({ page }) => {
  await mockRecommend(page, ANSWER);
  await page.goto("/");
  await idle(page);
  await page.getByTestId("task-recommend").click();
  await page.getByRole("button", { name: "Recommend", exact: true }).click();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("recommend-form")).toHaveCount(0);
  await page.getByTestId("task-recommend").click();
  await page.getByRole("button", { name: "Recommend", exact: true }).click();
  await page.getByTestId("recommend-form").getByRole("button", { name: "More: Stations to add" }).click();
  await page.getByTestId("recommend-form").getByRole("button", { name: "Recommend", exact: true }).click();
  await expect(page.getByTestId("recommend-panel")).toBeVisible();
  await expect(page.getByTestId("recommend-out-of-date")).toHaveCount(0);
  await page.getByTestId("task-explore").click();
  const list = page.getByTestId("scenario-list");
  await list.getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Snow" }).check();
  await expect(page.getByTestId("recommend-out-of-date")).toBeVisible();
  await page.getByTestId("recommend-panel").getByRole("button", { name: "Close recommendation" }).click();
  await expect(page.getByTestId("recommend-panel")).toHaveCount(0);
});

// A real recommendation for Sofia. Opt in with SCT_E2E_RECOMMEND_FILE (the recommend job's answer).
test("a real recommendation for Sofia", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_RECOMMEND_FILE, "needs a result file");
  const fs = await import("node:fs");
  const answer = JSON.parse(fs.readFileSync(process.env.SCT_E2E_RECOMMEND_FILE!, "utf-8"));
  await mockRecommend(page, answer);
  await page.goto("/");
  await idle(page);
  await page.getByTestId("task-recommend").click();
  await page.getByRole("button", { name: "Recommend", exact: true }).click();
  await page.getByTestId("recommend-form").getByRole("button", { name: "Recommend", exact: true }).click();
  await expect(page.getByTestId("recommend-panel")).toBeVisible();
  await expect(page.locator(".recommend-point[data-recommend]")).toHaveCount(answer.stations.length);
  const pts = answer.stations.map((s: { location: [number, number] }) => s.location);
  await page.evaluate((p) => {
    const m = (window as unknown as W).__sctMap;
    const xs = p.map((q: number[]) => q[0]), ys = p.map((q: number[]) => q[1]);
    m.fitBounds([[Math.min(...xs) - 0.02, Math.min(...ys) - 0.015], [Math.max(...xs) + 0.02, Math.max(...ys) + 0.015]], { duration: 0 });
  }, pts);
  await idle(page);
  await page.screenshot({ path: "../board/shots/P6-10/real-recommendation.png" });
});
