import { test, expect, type Page } from "@playwright/test";

type W = { __sctMap: import("maplibre-gl").Map };
const idle = (page: Page) => page.waitForFunction(() => {
  const m = (window as unknown as W).__sctMap;
  return m?.loaded() && !m.isMoving();
}, undefined, { timeout: 30000 });

test("first-use walkthrough, every task, station and place inspection", async ({page}) => {
  await page.goto("/");
  await idle(page);
  await expect(page.getByTestId("results-empty")).toContainText("Choose a task");
  const tools = page.getByTestId("action-bar");
  const guide = page.getByTestId("guide");
  // each task's tools: the ones that place are on as soon as the task is chosen
  for (const [task, action, hint, count] of [
    ["explore", "Scenario", "weather", 1], ["works", "Works: Closed", "street", 2], ["district", "District", "layout", 1],
    ["incident", "More: Ambulance crews needed", "crews", 4], ["recommend", "Recommend", "new or moved stations", 1],
    ["stations", "Ambulance", "station", 4],
  ] as const) {
    await page.getByTestId("task-" + task).click();
    await expect(guide).toContainText(hint);
    await expect(tools.getByRole("button", { name: new RegExp("^" + action) }).first()).toBeEnabled();
    await expect(tools.getByRole("button")).toHaveCount(count);
    await expect(page.getByTestId("top-strip")).toHaveCount(["explore","incident"].includes(task) ? 1 : 0);
    if (task === "district" || task === "recommend") {
      await tools.getByRole("button", { name: action, exact: true }).click();
      await expect(page.getByRole("dialog")).toBeVisible();
    }
    await page.screenshot({path: "../board/shots/P8-10/" + task + ".png"});
  }
  await page.getByTestId("task-explore").click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  const marker = page.locator('[data-station="a01"]');
  await expect(marker).toHaveAttribute("title", /Ambulance/);
  await marker.click();
  const popup = page.getByTestId("place-popup");
  await expect(popup).toHaveCount(1);
  await expect(popup).toContainText(/\d+ crews available/);
  await expect(popup).toContainText(/\d+ street nodes/);
  await page.screenshot({path: "../board/shots/P8-11/station.png"});
  await popup.getByRole("button", {name:"Edit crews"}).click();
  await expect(page.locator("#edit-station-crews")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(popup).toHaveCount(0);
  const canvas = page.locator("canvas.maplibregl-canvas");
  await canvas.click();
  for (const label of ["Ambulance", "Fire", "Night / day", "Changes here"]) await expect(popup).toContainText(label);
  await expect(popup).toContainText(/\d+ \/ \d+/);
  await page.screenshot({path: "../board/shots/P8-11/place.png"});
  await popup.getByRole("button", {name:"Close popup"}).click();
  await expect(popup).toHaveCount(0);
  await canvas.click();
  await expect(popup).toHaveCount(1);
  await canvas.click({position:{x:120, y:240}});
  await expect(popup).toHaveCount(0);
});

test("street outlines are independent, persistent and off by default on heat maps", async ({page}) => {
  await page.goto("/");
  await idle(page);
  // the toggle sits at the bottom of the View dropdown
  const toggle = page.getByLabel("Street outlines");
  const openView = async () => { if (!(await toggle.isVisible())) await page.getByRole("button", {name:/^View: /}).click(); };
  const choose = async (view: RegExp) => { await openView(); await page.getByRole("option", {name:view}).click(); await openView(); };
  const visibility = () => page.evaluate(() => (window as unknown as W).__sctMap.getLayoutProperty("street-edges", "visibility"));
  await openView();
  await expect(toggle).toBeChecked();
  await toggle.uncheck();
  await expect.poll(visibility).toBe("none");
  await choose(/Population/);
  await expect(toggle).not.toBeChecked();
  await toggle.check();
  await expect.poll(visibility).toBe("visible");
  await page.reload();
  await idle(page);
  await openView();
  await expect(toggle).not.toBeChecked();
  await choose(/Population/);
  await expect(toggle).toBeChecked();
  await toggle.uncheck();
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => (window as any).__sctPopulation?.match(/^present\|true\|\d+/));
  await idle(page);
  await page.screenshot({path:"../board/shots/P8-08/population.png"});
});

test("3D outlines, shaded sides and camera bounds", async ({page}) => {
  await page.goto("/");
  await idle(page);
  await page.evaluate(() => (window as unknown as W).__sctMap.jumpTo({center:[23.3225,42.6965], zoom:16.5}));
  await idle(page);
  await expect.poll(() => page.evaluate(() => Math.round((window as unknown as W).__sctMap.getPitch()))).toBe(56);
  await expect.poll(() => page.evaluate(() => (window as unknown as W).__sctMap
    .queryRenderedFeatures({layers:["roof-edges"]}).length)).toBeGreaterThan(0);
  await page.screenshot({path:"../board/shots/P8-09/blocks.png"});
  await page.evaluate(() => (window as unknown as W).__sctMap.setPitch(12));
  await idle(page);
  await expect.poll(() => page.evaluate(() => Math.round((window as unknown as W).__sctMap.getPitch()))).toBe(56);
});
