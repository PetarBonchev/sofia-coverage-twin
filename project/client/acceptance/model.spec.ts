import { expect, test, type Page } from "@playwright/test";

const shot = (page: Page, name: string) => page.screenshot({path: "../board/shots/" + name + ".png"});
const nav = (page: Page, name: string) => page.getByRole("navigation").getByRole("button", { name, exact: true }).click();
type W = { __sctMap: import("maplibre-gl").Map; __sctPainted?: string; __sctAreas?: string };
async function idle(page: Page) {
  await page.waitForFunction(() => {
    const m = (window as unknown as W).__sctMap;
    return m?.loaded() && !m.isMoving();
  }, undefined, {timeout: 60000});
}
const ready = async (page: Page) => {
  await expect(page.getByTestId("headline-ambulance")).toBeVisible();
  await expect(page.locator(".kpi-stale")).toHaveCount(0);
  await idle(page);
};

test("panel grips resize, persist, collapse and restore", async ({ page }) => {
  await page.goto("/");
  await idle(page);
  for (const [side, delta] of [["left", 57], ["right", -40]] as const) {
    const grip = page.getByTestId("resize-" + side);
    const original = Number(await grip.getAttribute("aria-valuenow"));
    const box = (await grip.boundingBox())!;
    await page.mouse.move(box.x + 4, 420);
    await page.mouse.down();
    await page.mouse.move(box.x + 4 + delta, 420, {steps: 6});
    await page.mouse.up();
    await page.reload();
    await idle(page);
    await expect(grip).toHaveAttribute("aria-valuenow", String(original + Math.abs(delta)));
    await shot(page, "P10-06/" + side);
    await grip.dblclick();
    await expect(grip).toHaveAttribute("aria-valuenow", String(original));
  }
  await page.getByRole("button", {name: "Collapse panel"}).click();
  await expect(page.getByTestId("resize-left")).toHaveCount(0);
  await page.getByRole("button", {name: "Expand panel"}).click();
  await expect(page.getByTestId("resize-left")).toBeVisible();
});

test("shared model, probability map, legend and activity", async ({ page, request }) => {
  test.skip(!process.env.SCT_ACCEPTANCE_DB || process.env.SCT_ACCEPTANCE_DB === "sct", "uses a separate acceptance database");
  const url = "/api/v1/settings/model";
  const before = (await (await request.get(url)).json()).values;
  const {limit_s, cutoff, walk_speed} = before;
  await page.goto("/");
  await idle(page);
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/processes/coverage/execution", async route => { await gate; await route.continue(); }, {times: 1});
  try {
    await page.getByRole("button", { name: "Run a scenario" }).click();
    const line = page.getByTestId("progress-line");
    await expect(line).toBeVisible();
    const box = (await page.getByTestId("activity").boundingBox())!;
    const bar = (await line.boundingBox())!;
    expect([bar.x, bar.y, bar.width]).toEqual([box.x, box.y, box.width]);
    await shot(page, "P10-04/loading");
    release();
    await ready(page);
    await expect(line).toBeHidden();
    await expect(page.locator(".scale-labels")).toContainText("100%");
    await shot(page, "P9-04/chance");
    await shot(page, "P10-02/top");
    const style = await page.addStyleTag({ content: ".top-right {position: absolute; right: 0; top: calc(100vh - 152px);}" });
    await shot(page, "P10-02/lower");
    await style.evaluate(el => el.remove());
    const view = page.getByTestId("view-dropdown").locator(".dropdown-button");
    await view.click();
    const check = page.locator(".street-switch");
    const was = await check.isChecked();
    await check.click();
    await shot(page, "P10-03/switch");
    await page.getByRole("option", {name: /Areas/}).click();
    await page.waitForFunction(() => (window as unknown as W).__sctAreas?.includes("ambulance|480|true"));
    await page.getByRole("button", {name: "Switch ambulance time limit"}).click();
    await page.waitForFunction(() => (window as unknown as W).__sctAreas?.includes("ambulance|900|true"));
    await idle(page);
    await shot(page, "P9-05/extended");
    await page.getByRole("button", {name: "Switch ambulance time limit"}).click();
    await view.click();
    await page.getByRole("option", {name: /Streets/}).click();
    await view.click();
    expect(await check.isChecked()).toBe(!was);
    await check.click();
    await page.keyboard.press("Escape");
    const legend = page.locator(".legend-button");
    await legend.click();
    const editor = page.locator(".base-editor");
    const field = editor.getByRole("spinbutton").first();
    await field.fill("45");
    await editor.getByText("Apply").click();
    await expect(editor.getByRole("alert")).toBeVisible();
    await field.fill("10");
    await shot(page, "P10-01/edit");
    await editor.getByText("Apply").click();
    await expect(page.locator(".limit-button")).toContainText("10 min");
    await expect(page.getByTestId("headline-ambulance")).toContainText("10 min");
    await legend.click();
    await editor.getByText("Reset to default").click();
    await expect(page.locator(".limit-button")).toContainText("8 min");
    await ready(page);
    await nav(page, "Settings");
    await page.getByTestId("group-ambulance").locator("summary").first().click();
    await shot(page, "P9-01/model");
    await page.getByTestId("group-ambulance").locator("summary").first().click();
    const stations = page.getByTestId("crews-ambulance");
    await stations.scrollIntoViewIfNeeded();
    expect(await stations.locator("input").evaluateAll(els => els.reduce((n, el) => n + Number((el as HTMLInputElement).value), 0))).toBe(30);
    await shot(page, "P9-02/shift");
    await page.getByTestId("group-routing").locator("summary").first().click();
    const row = page.getByTestId("model-walk_speed");
    await row.locator("input").fill("-1");
    await expect(row.getByRole("alert")).toContainText("1 and 10");
    await row.locator("input").fill("5");
    await row.getByText("Apply").click();
    await expect(row).toContainText("Default 4.5");
    await row.getByText("Reset to default").click();
    await expect(row.locator("input")).toHaveValue("4.5");
    await page.getByTestId("group-routing").locator("summary").first().click();
    for (const theme of ["mist", "sage"]) {
      await page.locator(".theme-picker select").selectOption(theme);
      await page.locator(".screen-body").evaluate(el => el.scrollTop = 0);
      await shot(page, "P10-05/" + theme + "-settings");
      await nav(page, "Map");
      await ready(page);
      await shot(page, "P10-05/" + theme + "-map");
      await nav(page, "Results");
      await expect(page.getByTestId("district-table")).toBeVisible();
      await shot(page, "P10-05/" + theme + "-results");
      await nav(page, "Data sources");
      await expect(page.getByTestId("sources-table")).toBeVisible();
      await shot(page, "P10-05/" + theme + "-data");
      await nav(page, "Settings");
    }
  } finally {
    release();
    expect((await request.put(url, { data: { limit_s, cutoff, walk_speed } })).ok()).toBeTruthy();
  }
});

test("ambulance dispatch shows likelihood, route, perimeter and likely positions", async ({ page }) => {
  await page.goto("/");
  await idle(page);
  await page.getByTestId("task-incident").click();
  await expect(page.getByTestId("incident-draft")).toBeVisible();
  await page.locator("canvas.maplibregl-canvas").click();
  await expect(page.getByTestId("scenario-list")).toContainText("1 ambulance");
  await page.getByTestId("view-dropdown").locator(".dropdown-button").click();
  await page.getByRole("option", {name: /Routes/}).click();
  await expect(page.locator(".fleet-note")).toContainText(/On time \d+%/);
  await expect(page.locator(".route-label")).toBeVisible();
  await idle(page);
  const counts = await page.evaluate(() => ["reach", "starts"].map(layer =>
    (window as unknown as W).__sctMap.queryRenderedFeatures({ layers: [layer] }).length));
  expect(counts.every(n => n > 0)).toBe(true);
  await ready(page);
  await shot(page, "P9-06/dispatch");
});
