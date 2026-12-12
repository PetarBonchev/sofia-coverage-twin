// P6-02: the areas view (coverage/view rule 2) from a mocked `areas` job over real street tiles.
import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map; __sctAreas?: string; __sctPainted?: string };

async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as Partial<W>).__sctMap;
    try { return !!m && m.isSourceLoaded("streets") && m.areTilesLoaded() && !m.isMoving(); } catch { return false; }
  }, undefined, { timeout: 30_000 });
}

function job(page: Page, process: string, result: () => unknown) {
  return Promise.all([
    page.route(`**/api/v1/processes/${process}/execution`, (r) =>
      r.fulfill({ status: 201, json: { job_id: process, status: "queued", progress: 0, data_version: "2026-12-11" } })),
    page.route(`**/api/v1/jobs/${process}`, (r) =>
      r.fulfill({ json: { job_id: process, status: "done", progress: 1, data_version: "2026-12-11" } })),
    page.route(`**/api/v1/jobs/${process}/results`, (r) => r.fulfill({ json: result() })),
  ]);
}

test("switching to the areas view paints every cell by its time and back", async ({ page }) => {
  await page.goto("/");
  await idle(page);
  const b = await page.evaluate(() => (window as unknown as W).__sctMap.getBounds().toArray());
  const [[w, s], [e, n]] = b;
  const W_ = 60, H = 40;
  // times grow from west to east (0 → 40 min); the top row is outside the city, the last column not reached
  const vals: number[] = [];
  for (let y = 0; y < H; y++) for (let x = 0; x < W_; x++) vals.push(y === 0 ? 65534 : x === W_ - 1 ? 65535 : Math.round((x / W_) * 2400));
  const b64 = Buffer.from(new Uint16Array(vals).buffer).toString("base64");
  await job(page, "coverage", () => ({ data_version: "2026-12-11", street_time_s: { ambulance: {}, fire: {} } }));
  await job(page, "areas", () => ({ data_version: "2026-12-11", width: W_, height: H, cell_m: 100, encoding: "uint16-le-base64",
    outside: 65534, not_reached: 65535, corners: [[w, n], [e, n], [e, s], [w, s]], time_s: { ambulance: b64, fire: b64 } }));

  await page.getByRole("button", { name: "Run a scenario" }).click();
  await page.getByRole("button", { name: "View: Streets" }).click();
  await page.getByRole("listbox", { name: "View" }).getByRole("option", { name: /Areas/ }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctAreas === "ambulance|480|true");
  await idle(page);
  const layer = await page.evaluate(() => {
    const m = (window as unknown as W).__sctMap;
    const ids = m.getStyle().layers.map((l) => l.id);
    return { visible: m.getLayoutProperty("areas", "visibility"), below: ids.indexOf("areas") < ids.indexOf("street-edges"),
      streets: m.getPaintProperty("streets", "line-color") };
  });
  expect(layer).toEqual({ visible: "visible", below: true, streets: "#F6F2EA" });
  await page.screenshot({ path: "../board/shots/P6-02/areas.png" });

  await page.getByRole("button", { name: "View: Areas" }).click();
  await page.getByRole("listbox", { name: "View" }).getByRole("option", { name: /Streets/ }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctAreas === "ambulance|480|false");
  expect(await page.evaluate(() => (window as unknown as W).__sctMap.getLayoutProperty("areas", "visibility"))).toBe("none");
});

// Real results computed on the server, served through the job mocks. Opt in with
// SCT_E2E_AREAS_FILE and SCT_E2E_COVERAGE_FILE (result JSON of the areas and coverage jobs).
test("the areas view of a real result", async ({ page }) => {
  test.skip(!process.env.SCT_E2E_AREAS_FILE || !process.env.SCT_E2E_COVERAGE_FILE, "needs result files");
  const fs = await import("node:fs");
  const read = (f: string) => JSON.parse(fs.readFileSync(f, "utf-8"));
  await job(page, "coverage", () => read(process.env.SCT_E2E_COVERAGE_FILE!));
  await job(page, "areas", () => read(process.env.SCT_E2E_AREAS_FILE!));
  await page.goto("/");
  await idle(page);
  await page.getByRole("button", { name: "Run a scenario" }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctPainted?.includes("|ambulance|"));
  await page.screenshot({ path: "../board/shots/P6-01/real-streets-rush.png" });
  await page.getByRole("button", { name: "View: Streets" }).click();
  await page.getByRole("listbox", { name: "View" }).getByRole("option", { name: /Areas/ }).click();
  await page.waitForFunction(() => (window as unknown as W).__sctAreas === "ambulance|480|true", undefined, { timeout: 30_000 });
  await idle(page);
  await page.screenshot({ path: "../board/shots/P6-02/real-areas.png" });
});
