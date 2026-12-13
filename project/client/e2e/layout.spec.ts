import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/");
});

test("left panel collapses to a tab on the screen edge and expands again", async ({ page }) => {
  const panel = page.getByTestId("left-panel");
  const wide = (await panel.boundingBox())!.width;
  await page.getByRole("button", { name: "Collapse panel" }).click();
  await expect(page.getByText("This scenario")).toBeHidden();
  const tab = (await page.getByRole("button", { name: "Expand panel" }).boundingBox())!;
  expect(tab.x).toBe(0);                                                              // stuck to the edge
  expect(tab.width).toBeLessThan(30);
  await page.getByRole("button", { name: "Expand panel" }).click();
  expect((await panel.boundingBox())!.width).toBe(wide);
});

test("full screen hides the side panels and keeps the map buttons; the same control brings them back", async ({ page }) => {
  await page.screenshot({ path: "../board/shots/P5-02/layout.png" });
  const slot = async (name: string) => {   // the control's place inside the map: top right, under zoom/north/locate
    const b = (await page.getByRole("button", { name }).boundingBox())!, m = (await page.getByTestId("map-canvas").boundingBox())!;
    return { right: Math.round(m.x + m.width - b.x - b.width), top: Math.round(b.y - m.y) };
  };
  const before = await slot("Full screen");
  await page.getByRole("button", { name: "Full screen" }).click();
  for (const id of ["left-panel", "results-panel"]) await expect(page.getByTestId(id)).toHaveCount(0);
  for (const id of ["top-strip", "action-bar"]) await expect(page.getByTestId(id)).toBeVisible();
  await expect(page.getByTestId("map-controls")).toBeVisible();
  const map = (await page.getByTestId("map-canvas").boundingBox())!;
  expect(map.width).toBe(1280);
  expect(await slot("Show panels")).toEqual(before);
  await page.screenshot({ path: "../board/shots/P5-02/full-screen.png" });
  await page.getByRole("button", { name: "Show panels" }).click();
  await expect(page.getByTestId("left-panel")).toBeVisible();
  await expect(page.getByTestId("results-panel")).toBeVisible();
  await expect(page.getByTestId("action-bar")).toBeVisible();
});

test("the map buttons hide and come back, on their own and in full screen", async ({ page }) => {
  await page.getByRole("button", { name: "Hide map buttons" }).click();
  for (const id of ["top-strip", "action-bar"]) await expect(page.getByTestId(id)).toHaveCount(0);
  await expect(page.getByTestId("left-panel")).toBeVisible();
  await expect(page.getByTestId("map-controls")).toBeVisible();
  await page.getByRole("button", { name: "Full screen" }).click();
  await expect(page.getByTestId("top-strip")).toHaveCount(0);
  await page.getByRole("button", { name: "Show map buttons" }).click();
  for (const id of ["top-strip", "action-bar"]) await expect(page.getByTestId(id)).toBeVisible();
  await expect(page.getByTestId("left-panel")).toHaveCount(0);
});

test("the results panel collapses to a tab on the screen edge and reopens", async ({ page }) => {
  const width = async () => (await page.getByTestId("results-panel").boundingBox())!.width;
  const wide = await width();
  await page.getByRole("button", { name: "Collapse results" }).click();
  const tab = (await page.getByRole("button", { name: "Show results" }).boundingBox())!;
  expect(tab.x + tab.width).toBeCloseTo(1280, 0);                                     // a tab stuck to the right edge
  expect(tab.width).toBeLessThan(30);
  await page.getByRole("button", { name: "Show results" }).click();
  expect(await width()).toBe(wide);
});

test("results expand opens the full results screen", async ({ page }) => {
  await page.getByRole("button", { name: "Open full results" }).click();
  await expect(page.getByTestId("full-results")).toBeVisible();
  await page.getByRole("button", { name: "Back to map" }).click();
  await expect(page.getByTestId("map-canvas")).toBeVisible();
});

test("a phone gets the larger-screen notice", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await expect(page.getByRole("alert")).toContainText("larger screen");
});
