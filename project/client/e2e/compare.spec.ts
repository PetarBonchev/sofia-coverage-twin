// P6-11: the compare outputs on screen (compare/logic): A/B/difference KPIs, the difference map, white-spot
// changes, the full screen, and the unchanged twin disabled when A has no changes (rule 4).
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map; __sctPainted?: string };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.loaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
}
const px = (page: Page, lonlat: [number, number]) =>
  page.evaluate((ll) => { const m = (window as unknown as W).__sctMap; const p = m.project(ll); const r = m.getCanvas().getBoundingClientRect();
    return { x: r.left + p.x, y: r.top + p.y }; }, lonlat);

const cell = (a: number, b: number, better: string) => ({ a, b, diff: Math.round((a - b) * 10) / 10, better });
function answer(ids: number[], b: unknown) {
  // every third street almost 7 min slower, every fifth 2 min faster, the rest the same
  const diff = Object.fromEntries(ids.map((id, k) => [id, k % 3 === 0 ? 400 : k % 5 === 0 ? -120 : 0]));
  return {
    data_version: "2026-12-11", data_version_a: "2026-12-11", data_version_b: "2026-12-11",
    scenario_a: {}, scenario_b: b, headline: { ambulance: "reached_8", fire: "reached_10" },
    kpis: {
      city: { ambulance: { reached_8: cell(21.3, 23.0, "worse"), avg_time_s: cell(512, 498, "worse") },
        fire: { reached_10: cell(44.1, 44.1, "same") }, white_spot_people: cell(9100, 8400, "worse") },
      districts: { "3": { ambulance: { reached_8: cell(30.2, 33.0, "worse") }, fire: { reached_10: cell(50, 50, "same") }, white_spot_people: cell(100, 80, "worse") },
        "7": { ambulance: { reached_8: cell(12, 12, "same") }, fire: { reached_10: cell(40, 39, "better") }, white_spot_people: cell(0, 0, "same") } },
    },
    street_diff_s: { ambulance: diff, fire: {} },
    white_spots: { entered: [{ id: 1, location: [23.32, 42.69], people: 120 }, { id: 2, location: [23.33, 42.695], people: 40 }],
      left: [{ id: 3, location: [23.30, 42.70], people: 30 }], entered_people: 160, left_people: 30 },
  };
}

async function mockCompare(page: Page, reply: (inputs: { b: unknown }) => unknown) {
  const asked: { a: unknown; b: unknown }[] = [];
  let last: unknown = null;
  await page.route("**/api/v1/scenarios", (r) => r.request().method() === "GET"
    ? r.fulfill({ json: { scenarios: [
      { id: "s-old", name: "Old plan", data_version: "2026-12-11", scenario: {}, is_reference: false, created_at: "2026-12-01T10:00:00Z" },
      { id: "s-ref", name: "Baseline 2026", data_version: "2026-12-11", scenario: {}, is_reference: true, created_at: "2026-11-01T10:00:00Z" }] } })
    : r.continue());
  await page.route("**/api/v1/processes/compare/execution", async (r) => {
    const inputs = (r.request().postDataJSON() as { inputs: { a: unknown; b: unknown } }).inputs;
    asked.push(inputs);
    last = reply(inputs);
    await r.fulfill({ status: 201, json: { job_id: "cmp", status: "queued", progress: 0, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/cmp", (r) => r.fulfill({ json: { job_id: "cmp", status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/cmp/results", (r) => r.fulfill({ json: last }));
  return asked;
}

test("rule 4: with no changes the twin is disabled and nothing is compared; a reference can be chosen", async ({ page }) => {
  let ids: number[] = [];
  const asked = await mockCompare(page, (i) => answer(ids, i.b));
  await page.goto("/");
  await idle(page);
  ids = await page.evaluate(() => [...new Set((window as unknown as W).__sctMap
    .querySourceFeatures("streets", { sourceLayer: "streets" }).map((f) => Number(f.id)))]);
  await page.getByTestId("results-panel").getByRole("button", { name: "Compare" }).click();
  const panel = page.getByTestId("compare-panel");
  await expect(panel).toBeVisible();
  const side = panel.getByTestId("compare-side");
  await expect(side).toHaveValue("ref:now");                                       // the twin is not offered by default
  await expect(side.locator('option[value="twin"]')).toBeDisabled();
  await expect.poll(() => asked.length).toBe(1);
  expect(asked[0].b).toEqual({ reference: "now" });
  // saved scenarios: the one marked as a reference first
  await expect(side.locator("optgroup").nth(1).locator("option").first()).toContainText("Baseline 2026 · reference");
  await side.selectOption("saved:s-old");
  await expect.poll(() => asked.at(-1)?.b).toEqual({ scenario_id: "s-old" });
  // choosing the twin by force is refused on screen without asking the server
  await page.evaluate(() => {
    const s = document.querySelector('[data-testid="compare-side"]') as HTMLSelectElement;
    (s.querySelector('option[value="twin"]') as HTMLOptionElement).disabled = false;
  });
  const n = asked.length;
  await side.selectOption("twin");
  await expect(page.getByTestId("compare-nothing")).toContainText("nothing to compare");
  await expect(panel.getByTestId("compare-kpis")).toHaveCount(0);
  expect(asked.length).toBe(n);
});

test("a change against its unchanged twin: KPIs, the difference map, white spots and the full screen", async ({ page }) => {
  let ids: number[] = [];
  const asked = await mockCompare(page, (i) => answer(ids, i.b));
  await page.goto("/");
  await idle(page);
  ids = await page.evaluate(() => [...new Set((window as unknown as W).__sctMap
    .querySourceFeatures("streets", { sourceLayer: "streets" }).map((f) => Number(f.id)))]);
  expect(ids.length).toBeGreaterThan(100);
  // a change: one incident
  await page.getByTestId("task-incident").click();
  const at = await px(page, [23.3219, 42.6977]);
  await page.mouse.click(at.x, at.y);
  await expect(page.getByTestId("change-count")).toHaveText("1 change");
  await page.keyboard.press("Escape");

  await page.getByTestId("results-panel").getByRole("button", { name: "Compare" }).click();
  const panel = page.getByTestId("compare-panel");
  await expect(panel.getByTestId("compare-side")).toHaveValue("twin");             // rule 3: the shortcut is the default
  await expect.poll(() => asked.length).toBe(1);
  expect(asked[0].b).toBe("twin");
  const kpis = panel.getByTestId("compare-kpis");
  const head = kpis.locator("tr.compare-headline");
  await expect(head).toContainText("Reached within 8 min");
  await expect(head).toContainText("21.3%");
  await expect(head).toContainText("23.0%");
  await expect(head.locator("td").nth(2)).toHaveText("−1.7 pp");                    // the spec's example: worse
  await expect(head.locator("td").nth(2)).toHaveAttribute("data-better", "worse");
  await expect(kpis.getByRole("row", { name: /People in white spots/ }).locator("td").nth(2)).toHaveText("+700");   // rule 6: lower is better
  await expect(page.getByTestId("compare-white-spots")).toContainText("160 people in 2 places entered white spots");
  await expect(page.getByTestId("compare-white-spots")).toContainText("30 people in 1 place left white spots");

  // the difference map: streets on the purple–grey–orange scale, the legend, the white-spot changes
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.startsWith("compare|"));
  const states = await page.evaluate((x) => x.map((id) => (window as unknown as W).__sctMap
    .getFeatureState({ source: "streets", sourceLayer: "streets", id }).colour), [ids[0], ids[5], ids[1]]);
  expect(states[0]).toBe("#E66101");                                                // past 5 min slower: full orange
  expect(states[2]).toBe("#F2F2F2");                                                // the same: grey
  const [r, , b] = [1, 3, 5].map((i) => parseInt(states[1].slice(i, i + 2), 16));
  expect(b).toBeGreaterThan(r);                                                     // 2 min faster: towards purple
  expect(states[1]).not.toBe("#5E3C99");
  const legend = page.getByTestId("compare-legend");
  await expect(legend).toContainText("Compared with: Unchanged twin");
  await expect(legend).toContainText("New white spots");                              // F1: the dots are explained
  await expect(page.getByTestId("limit-box")).toHaveCount(0);                         // the time scale would say the wrong thing
  await page.evaluate(() => (window as unknown as W).__sctMap.jumpTo({ center: [23.32, 42.695], zoom: 13.5 }));
  await idle(page);
  const circles = await page.evaluate(() => (window as unknown as W).__sctMap.queryRenderedFeatures({ layers: ["compare-white"] }).length);
  expect(circles).toBe(3);
  await page.screenshot({ path: "../board/shots/P6-11/compare.png" });

  // F1: an editing task shows the normal map; Explore brings the comparison back
  await page.getByTestId("task-stations").click();
  await expect(legend).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => (window as unknown as W).__sctMap.queryRenderedFeatures({ layers: ["compare-white"] }).length)).toBe(0);
  await expect(panel).toBeVisible();
  await page.getByTestId("task-explore").click();
  await expect(legend).toBeVisible();

  // a change to A compares again
  await page.getByTestId("scenario-list").getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Snow" }).check();
  await expect.poll(() => asked.length).toBe(2);

  // the full screen: both services and every district
  await panel.getByRole("button", { name: "Open full comparison" }).click();
  const full = page.getByTestId("full-compare");
  await expect(full.getByTestId("compare-kpis-fire")).toContainText("±0.0 pp");
  const rows = full.getByTestId("compare-district-table").locator("tbody tr");
  await expect(rows).toHaveCount(2);
  await expect(rows.filter({ hasText: "30.2%" })).toContainText("−2.8 pp");
  await page.screenshot({ path: "../board/shots/P6-11/full.png" });
  await full.getByRole("button", { name: "Back to map" }).click();

  // closing compare brings the time colours back
  await legend.getByRole("button", { name: "Close comparison" }).click();
  await expect(page.getByTestId("compare-panel")).toHaveCount(0);
  await expect(page.getByTestId("compare-legend")).toHaveCount(0);
  await idle(page);
  const after = await page.evaluate(() => (window as unknown as W).__sctMap.queryRenderedFeatures({ layers: ["compare-white"] }).length);
  expect(after).toBe(0);
});

// A real comparison for Sofia. Opt in with SCT_E2E_COMPARE_FILE (the compare job's answer) and SCT_E2E_COMPARE_AT (lon,lat).
test("a real closed street against its unchanged twin", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_COMPARE_FILE || !process.env.SCT_E2E_COMPARE_AT, "needs a result file");
  const fs = await import("node:fs");
  const result = JSON.parse(fs.readFileSync(process.env.SCT_E2E_COMPARE_FILE!, "utf-8"));
  const at = process.env.SCT_E2E_COMPARE_AT!.split(",").map(Number) as [number, number];
  await mockCompare(page, () => result);
  await page.goto("/");
  await idle(page);
  await page.getByTestId("task-incident").click();
  const p = await px(page, at);
  await page.mouse.click(p.x, p.y);
  await page.keyboard.press("Escape");
  await page.getByTestId("results-panel").getByRole("button", { name: "Compare" }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.startsWith("compare|"), undefined, { timeout: 30_000 });
  await page.evaluate((c) => (window as unknown as W).__sctMap.jumpTo({ center: c, zoom: 12.5 }), at);
  await idle(page);
  await page.screenshot({ path: "../board/shots/P6-11/real-compare.png" });
});
