// P6-01: streets coloured from a coverage job result (coverage/view rule 1, core/view/time-scale).
// The coverage job is mocked; the street tiles come from the tiles service.
import { expect, test, type Page } from "@playwright/test";
import { colourFor } from "../src/map/timeScale";

type W = { __sctMap: import("maplibre-gl").Map; __sctPainted?: string };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.isSourceLoaded("streets") && m.areTilesLoaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 30_000 });
}

const timeOf = (id: number) => (id % 45 === 44 ? null : (id % 45) * 60);      // 0–43 min, some unreachable

test("a coverage result colours every street by its time; switching service recolours", async ({ page }) => {
  await page.goto("/");
  await idle(page);
  const ids: number[] = await page.evaluate(() => [...new Set((window as unknown as W).__sctMap
    .querySourceFeatures("streets", { sourceLayer: "streets" }).map((f) => Number(f.id)))]);
  expect(ids.length).toBeGreaterThan(100);
  const times = (k: number) => Object.fromEntries(ids.map((id) => [id, timeOf(id) === null ? null : timeOf(id)! * k]));
  let polls = 0;
  await page.route("**/api/v1/processes/coverage/execution", (r) =>
    r.fulfill({ status: 201, json: { job_id: "e2e", status: "queued", progress: 0, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/e2e", (r) =>
    r.fulfill({ json: { job_id: "e2e", process: "coverage", status: ++polls < 3 ? "running" : "done", progress: polls < 3 ? 0.4 : 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/e2e/results", (r) =>
    r.fulfill({ json: { data_version: "2026-12-11", street_time_s: { ambulance: times(1), fire: times(0.5) } } }));

  await page.getByRole("button", { name: "Run a scenario" }).click();
  await expect(page.getByTestId("progress-line")).toBeVisible();          // usability rule 2
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.includes("|ambulance|"));
  await idle(page);
  const colour = (id: number) => page.evaluate((i) => (window as unknown as W).__sctMap
    .getFeatureState({ source: "streets", sourceLayer: "streets", id: i })?.colour as string | undefined, id);
  const pick = (want: (t: number | null) => boolean) => ids.find((id) => want(timeOf(id)))!;
  expect(await colour(pick((t) => t === 0))).toBe("#126388");               // step 0
  expect(await colour(pick((t) => t === 480))).toBe("#8ADAD6");             // at the 8 min limit: step 9
  expect(await colour(pick((t) => t === 540))).toBe("#FFCA62");             // 9 min: first grey step
  expect(await colour(pick((t) => t === null))).toBe("#FFFFFF");            // unreachable: white spot
  const rendered = await page.evaluate(() => (window as unknown as W).__sctMap.queryRenderedFeatures({ layers: ["streets"] })
    .filter((f) => f.state?.colour).length);
  expect(rendered).toBeGreaterThan(100);
  await expect(page.getByTestId("progress-line")).toBeHidden();
  await page.screenshot({ path: "../board/shots/P6-01/streets.png" });

  await page.getByRole("button", { name: /^View: .* · Ambulance$/ }).click();
  await page.getByRole("listbox", { name: "Service" }).getByRole("option", { name: /Fire/ }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.includes("|fire|"));
  // fire has half the time and a 10 min limit: 20 min × 0.5 = 10 min is at the limit (step 9)
  expect(await colour(pick((t) => t === 1200))).toBe("#8ADAD6");
  expect(await colour(pick((t) => t === 540))).toBe(colourFor(270, 600, 2400));   // 4.5 min of 10: step 4
});

// With a running server (worker and data): a real coverage job end to end. Opt in with SCT_E2E_REAL=1.
test("a real coverage job colours the streets", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_REAL, "needs the running server with data");
  test.setTimeout(600_000);
  await page.goto("/");
  await idle(page);
  await page.getByRole("button", { name: "Run a scenario" }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.includes("|ambulance|"), undefined, { timeout: 580_000 });
  await idle(page);
  const coloured = await page.evaluate(() => (window as unknown as W).__sctMap.queryRenderedFeatures({ layers: ["streets"] })
    .filter((f) => f.state?.colour).length);
  expect(coloured).toBeGreaterThan(100);
  await page.screenshot({ path: "../board/shots/P6-01/real-run.png" });
});
