import { expect, test, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map; elapsed?: number };

// Time from the actual DOM input event to both visible status elements changing.
// The worker stays busy throughout. No network round trip can provide this answer.
async function immediate(page: Page, action: () => Promise<unknown>, text: string, job = false) {
  await page.evaluate(({text, job}) => {
    const w = window as unknown as W;
    delete w.elapsed;
    let start = 0;
    const mark = () => { if (!start) start = performance.now(); };
    const events = ["click", "input", "change"];
    events.forEach(e => document.addEventListener(e, mark, true));
    const observer = new MutationObserver(() => {
      if (!start) return;
      const selector = job ? ".feedback .activity" : ".feedback .change-feedback";
      const nodes = Array.from(document.querySelectorAll<HTMLElement>(selector));
      if (nodes.length !== 1 || !nodes.every(el => el.offsetHeight && el.innerText.includes(text))) return;   // on the map only
      w.elapsed = performance.now() - start;
      observer.disconnect();
      events.forEach(e => document.removeEventListener(e, mark, true));
    });
    observer.observe(document.body, {subtree:true, childList:true, characterData:true});
  }, {text, job});
  await action();
  await page.waitForFunction(() => (window as unknown as W).elapsed !== undefined, undefined, {timeout:3000});
  const elapsed = await page.evaluate(() => (window as unknown as W).elapsed!);
  console.log(text, elapsed);
  expect(elapsed, text).toBeLessThanOrEqual(100);
}

test("actions acknowledge edits on map and panel before jobs finish", async ({page}) => {
  await page.route("**/api/v1/processes/*/execution", route => route.fulfill({status:201,
    json:{job_id:"delay",status:"queued",progress:0}}));
  await page.route("**/api/v1/district-space", route => route.fulfill({json:{built_share:0,limit:0.05,free:true}}));
  await page.route("**/api/v1/jobs/delay", route => route.fulfill({json:{job_id:"delay",status:"running",progress:.45}}));
  await page.goto("/");
  const idle = async () => page.waitForFunction(() => {
    const m = (window as unknown as W).__sctMap;
    return m?.loaded() && !m.isMoving();
  });
  await idle();
  const button = (name:string) => page.getByRole("button",{name,exact:true});
  const canvas = page.locator("canvas.maplibregl-canvas");
  await immediate(page, () => button("Run a scenario").click(), "Street times", true);
  await expect(page.locator(".map-area .activity")).toContainText("45%");
  await page.getByRole("button",{name:/^View: Streets · Ambulance$/}).click();
  await immediate(page, () => page.getByRole("option",{name:/Fire/}).click(), "Fire");
  await page.getByRole("button",{name:/^View: Streets/}).click();
  await immediate(page, () => page.getByRole("option",{name:/Areas/}).click(), "Areas");
  const rows = page.getByTestId("scenario-list");
  await rows.getByRole("button").first().click();
  const hour = page.getByTestId("time-editor").getByLabel("Hour");
  const selected = (await hour.inputValue()) === "08" ? "09" : "08";
  await immediate(page, () => hour.selectOption(selected), selected + ":00");
  await rows.getByRole("button",{name:/Live weather/}).click();
  await immediate(page, () => page.getByRole("radio",{name:"Snow"}).check(), "Snow");
  await page.getByTestId("task-stations").click();
  await immediate(page, () => canvas.click(), "New station");
  await expect(page.locator('[data-station="new1"]')).toBeVisible();
  await page.locator('[data-station="new1"]').click();
  await immediate(page, () => button("More: Busy").click(), "Crews changed");
  await page.getByTestId("task-incident").click();
  await immediate(page, () => canvas.click({position:{x:270,y:340}}), "Incidents");
  await expect(page.locator("[data-incident]")).toHaveCount(1);
  await page.getByTestId("task-works").click();
  // At overview zoom a click zooms in. Measure editing at street level.
  await page.evaluate(() => (window as unknown as W).__sctMap.jumpTo({ zoom: 14 }));
  await idle();
  const at = await page.evaluate(() => {
    const m = (window as unknown as W).__sctMap;
    for (const f of m.queryRenderedFeatures({layers:["streets"]})) {
      if (f.geometry.type !== "LineString") continue;
      const p = m.project(f.geometry.coordinates[0] as [number,number]);
      if (p.x > 150 && p.x < 240 && p.y > 260 && p.y < 480) return {x:p.x,y:p.y};
    }
    throw new Error("Missing Sofia street");
  });
  await immediate(page, () => canvas.click({position:at}), "Street works");
  await page.getByTestId("task-district").click();
  await button("District").click();
  await page.getByTestId("district-picker").getByRole("option").filter({hasText:"Block quarter"}).click();
  await immediate(page, () => canvas.click({position:{x:400,y:310}}), "Future districts");
  await expect(page.locator(".district-loading")).toBeVisible();
  await page.screenshot({path:"../board/shots/P8-05/feedback.png"});
  await page.getByTestId("task-recommend").click();
  await button("Recommend").click();
  await immediate(page, () => page.getByTestId("recommend-form").getByRole("button",{name:"Recommend",exact:true}).click(), "Finding stations", true);
});
