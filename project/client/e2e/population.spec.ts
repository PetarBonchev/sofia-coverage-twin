// P6-03: the population heat map (population/view) from a mocked `population` job.
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map; __sctPopulation?: string };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.isSourceLoaded("streets") && m.areTilesLoaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 60_000 });
}

async function mockPopulation(page: Page, grid: (time: string) => unknown) {
  let last = "";
  await page.route("**/api/v1/processes/population/execution", async (r) => {
    last = (r.request().postDataJSON() as { inputs: { scenario: { time: string } } }).inputs.scenario.time;
    await r.fulfill({ status: 201, json: { job_id: "pop", status: "queued", progress: 0, data_version: "2026-12-11" } });
  });
  await page.route("**/api/v1/jobs/pop", (r) => r.fulfill({ json: { job_id: "pop", status: "done", progress: 1, data_version: "2026-12-11" } }));
  await page.route("**/api/v1/jobs/pop/results", (r) => r.fulfill({ json: grid(last) }));
}

async function toPopulation(page: Page) {
  await page.getByRole("button", { name: "View: Streets" }).click();
  await page.getByRole("listbox", { name: "View" }).getByRole("option", { name: /Population/ }).click();
}

test("the population view shows the heat map with its legend, and switches to residents", async ({ page }) => {
  await page.goto("/");
  await idle(page);
  const b = await page.evaluate(() => (window as unknown as W).__sctMap.getBounds().toArray());
  const [[w, s], [e, n]] = b;
  const W_ = 50, H = 40;
  const vals = (k: number) => {
    const v: number[] = [];
    for (let y = 0; y < H; y++) for (let x = 0; x < W_; x++) {
      const d = Math.hypot(x - W_ / 2, y - H / 2);
      v.push(d > 18 ? 65535 : Math.round(k * 10 * 300 / (1 + d * d / 8)));
    }
    return Buffer.from(new Uint16Array(v).buffer).toString("base64");
  };
  const edges = [0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512];
  await mockPopulation(page, () => ({ width: W_, height: H, corners: [[w, n], [e, n], [e, s], [w, s]], empty: 65535, hour: 14,
    data_version: "2026-12-11", edges: { present: edges, residents: edges }, people: { present: vals(1), residents: vals(0.5) } }));
  await toPopulation(page);
  const box = page.getByTestId("population-box");
  await expect(box).toBeVisible();
  await expect(page.getByTestId("limit-box")).toBeHidden();                         // the limit belongs to coverage views
  await expect(page.getByRole("button", { name: "Show: People present" })).toBeVisible();     // instead of Service
  await expect(page.getByTestId("service-dropdown")).toBeHidden();
  await expect(box.locator(".pop-legend li")).toHaveCount(10);                         // rule 7
  await expect(box.locator(".pop-legend li").last()).toHaveAttribute("aria-label", "256–512");
  await expect(box.locator(".pop-edges span")).toHaveCount(11);
  await page.waitForFunction(() => (window as unknown as W).__sctPopulation === "present|true|14");
  expect(await page.evaluate(() => (window as unknown as W).__sctMap.getLayoutProperty("population", "visibility"))).toBe("visible");
  await page.screenshot({ path: "../board/shots/P6-03/population.png" });

  await page.getByRole("button", { name: "Show: People present" }).click();             // rule 2
  await page.getByRole("listbox", { name: "Show" }).getByRole("option", { name: /Residents/ }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctPopulation === "residents|true|14");
  await page.getByRole("button", { name: "View: Population" }).click();
  await page.getByRole("listbox", { name: "View" }).getByRole("option", { name: /Streets/ }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctPopulation?.endsWith("|false|14"));
  await expect(page.getByTestId("limit-box")).toBeVisible();
});

// Real grids from the server for a weekday 11:00 and 03:00. Opt in with SCT_E2E_POP_DAY and SCT_E2E_POP_NIGHT.
test("real population by day and by night", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_POP_DAY || !process.env.SCT_E2E_POP_NIGHT, "needs result files");
  const fs = await import("node:fs");
  const read = (f: string) => JSON.parse(fs.readFileSync(f, "utf-8"));
  const day = read(process.env.SCT_E2E_POP_DAY!), night = read(process.env.SCT_E2E_POP_NIGHT!);
  await mockPopulation(page, (time) => (time.includes("T03:") ? night : day));
  await page.goto("/");
  await idle(page);
  const list = page.getByTestId("scenario-list");                                     // a weekday at 11:00, as computed
  await list.getByRole("button").first().click();
  await page.getByLabel("Date").fill("2026-12-14");
  await page.getByLabel("Hour").selectOption("11");
  await expect(list).toContainText("Mon 14 Dec 2026, 11:00");
  await list.getByRole("button").first().click();
  await toPopulation(page);
  await page.waitForFunction(() => /^present\|true\|\d+$/.test((window as unknown as W).__sctPopulation ?? ""), undefined, { timeout: 30_000 });
  await expect(page.getByTestId("population-box").locator(".pop-legend li")).toHaveCount(10);
  await idle(page);
  await page.screenshot({ path: "../board/shots/P6-03/real-population.png" });
});
