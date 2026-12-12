// P6-04: the results panel and the full Results screen (core/view/layout rule 7, kpis/logic).
import { expect, test, type Page } from "@playwright/test";

const area = (amb: number, fire: number) => ({
  ambulance: { reached_8: amb, reached_15: Math.min(100, amb + 30), avg_time_s: 720, p90_time_s: 1100 },
  fire: { reached_10: fire, buildings_10: fire - 4, avg_time_s: 540, p90_time_s: 820 },
  white_spot_people: 900, people_present: 20000, residents: 18000,
});
const cell = (a: number, b: number, better: string) => ({ a, b, diff: Math.round((a - b) * 10) / 10, better });
const MOCK = {
  data_version: "2026-12-11",
  kpis: { city: area(42.5, 71.2), headline: { ambulance: "reached_8", fire: "reached_10" },
    districts: Object.fromEntries(Array.from({ length: 8 }, (_, i) => [String(i + 1), area(10 * i + 3, 90 - 5 * i)])) },
  district_names: { 1: { bg: "Средец", en: "Sredets" }, 2: { bg: "Красно село", en: "Krasno Selo" } },
  baseline: { name: "now", kpis: { city: { ambulance: { reached_8: cell(42.5, 40.1, "better") }, fire: { reached_10: cell(71.2, 73, "worse") } }, districts: {} } },
};

async function mockJobs(page: Page, kpis: unknown, coverage: unknown) {
  const asked: { process: string; inputs: Record<string, unknown> }[] = [];
  await page.route("**/api/v1/processes/*/execution", async (r) => {
    const process = new URL(r.request().url()).pathname.split("/").at(-2)!;
    asked.push({ process, inputs: (r.request().postDataJSON() as { inputs: Record<string, unknown> }).inputs });
    await r.fulfill({ status: 201, json: { job_id: process, status: "queued", progress: 0, data_version: "2026-12-11" } });
  });
  await page.route(/\/api\/v1\/jobs\/[a-z]+$/, (r) => r.fulfill({ json: {
    job_id: new URL(r.request().url()).pathname.split("/").at(-1), status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/kpis/results", (r) => r.fulfill({ json: kpis }));
  await page.route("**/api/v1/jobs/coverage/results", (r) => r.fulfill({ json: coverage }));
  return asked;
}

test("after a run the panel shows the KPIs and lowest districts; expand shows the full screen", async ({ page }) => {
  await page.goto("/");
  const asked = await mockJobs(page, MOCK, { data_version: "2026-12-11", street_time_s: { ambulance: {}, fire: {} } });
  await page.getByRole("button", { name: "Run a scenario" }).click();
  const panel = page.getByTestId("results-panel");
  await expect(panel.getByTestId("headline-ambulance")).toContainText("42.5%");
  await expect(panel.getByTestId("headline-ambulance")).toContainText("+2.4 pp");
  expect(asked.find((a) => a.process === "kpis")?.inputs.baseline).toBe("now");
  await expect(panel.getByTestId("lowest-districts").getByRole("listitem")).toHaveCount(5);
  await expect(panel.getByTestId("lowest-districts").getByRole("listitem").first()).toContainText("Sredets");

  // the panel follows the Service dropdown
  await page.getByRole("button", { name: "Service: Ambulance" }).click();
  await page.getByRole("listbox", { name: "Service" }).getByRole("option", { name: /Fire/ }).click();
  await expect(panel.getByTestId("headline-fire")).toContainText("71.2%");
  await expect(panel.getByTestId("lowest-districts").getByRole("listitem").first()).toContainText("District 8");

  await panel.getByRole("button", { name: "Open full results" }).click();
  const full = page.getByTestId("full-results");
  await expect(full.getByTestId("kpis-ambulance")).toBeVisible();
  await expect(full.getByTestId("kpis-fire")).toBeVisible();
  await expect(full.getByTestId("district-table").locator("tbody tr")).toHaveCount(8);
  await full.getByRole("button", { name: "Back to map" }).click();
  await expect(page.getByTestId("results-panel")).toBeVisible();
});

// Real KPIs of Sofia for Monday 08:00, clear, against Now. Opt in with SCT_E2E_KPIS_FILE and SCT_E2E_COVERAGE_FILE.
test("real KPIs in the panel and the full screen", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_KPIS_FILE || !process.env.SCT_E2E_COVERAGE_FILE, "needs result files");
  const fs = await import("node:fs");
  const read = (f: string) => JSON.parse(fs.readFileSync(f, "utf-8"));
  await page.goto("/");
  await mockJobs(page, read(process.env.SCT_E2E_KPIS_FILE!), read(process.env.SCT_E2E_COVERAGE_FILE!));
  const list = page.getByTestId("scenario-list");
  await list.getByRole("button").first().click();
  await page.getByLabel("Date").fill("2026-12-14");
  await page.getByLabel("Hour").selectOption("08");
  await list.getByRole("button").first().click();
  await list.getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Clear" }).check();
  await list.getByRole("button", { name: /Clear/ }).click();
  await page.getByRole("button", { name: "Run a scenario" }).click();
  await expect(page.getByTestId("headline-ambulance")).toBeVisible();
  await page.waitForFunction(() => (window as unknown as { __sctPainted?: string }).__sctPainted?.includes("|ambulance|"), undefined, { timeout: 30_000 });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: "../board/shots/P6-04/panel.png" });
  await page.getByRole("button", { name: "Open full results" }).click();
  await expect(page.getByTestId("district-table").locator("tbody tr")).toHaveCount(24);
  await page.screenshot({ path: "../board/shots/P6-04/full.png" });
});
