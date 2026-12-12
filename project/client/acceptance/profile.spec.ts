import { test, expect } from "@playwright/test";

test("Sofia job, transport and draw timings", async ({page}) => {
  const started = Date.now();
  const tiles: number[] = []; page.on("requestfinished", r => { if (r.url().includes("/tiles/")) tiles.push(r.timing().responseEnd); });
  page.on("response", async r => {
    if (!r.url().endsWith("/results")) return;
    await r.finished();
    console.log("response", r.url(), Date.now()-started, r.request().timing().responseEnd);
  });
  await page.goto("/");
  const idle = async () => {
    await page.waitForFunction(() => (window as any).__sctMap?.loaded());
    console.log("idle", Date.now()-started);
  };
  await idle();
  await page.getByRole("button",{name:"Run a scenario"}).click();
  await page.waitForFunction(() => (window as any).__sctPainted);
  await idle();
  await expect(page.getByTestId("headline-ambulance")).toBeVisible({timeout:180000});
  await page.getByTestId("view-dropdown").locator("button").first().click();
  await page.getByRole("option",{name:/Areas/}).click();
  await page.waitForFunction(() => (window as any).__sctAreas);
  await idle();
  await page.evaluate(() => (window as any).__sctMap.jumpTo({center:[23.34,42.676],zoom:14}));
  await idle();
  const mode = page.getByTestId("task-mode");
  if (await mode.count()) await mode.selectOption("district");
  await page.getByRole("button",{name:"District",exact:true}).click();
  await page.getByTestId("district-picker").getByRole("option").filter({hasText:"Block quarter"}).click();
  await page.locator("canvas.maplibregl-canvas").click();
  await page.waitForFunction(() => /^1\|\d+/.test((window as any).__sctDistrict));
  await idle();
  await expect(page.locator(".kpi-stale")).toHaveCount(0,{timeout:180000});
  console.log("tiles",tiles.length,Math.max(...tiles),tiles.reduce((a,b)=>a+b,0)/tiles.length);
});
