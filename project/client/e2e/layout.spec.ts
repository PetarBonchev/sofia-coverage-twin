import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/");
});

test("left panel collapses to an icon strip and expands again", async ({ page }) => {
  const panel = page.getByTestId("left-panel");
  const wide = (await panel.boundingBox())!.width;
  await page.getByRole("button", { name: "Collapse panel" }).click();
  const narrow = (await panel.boundingBox())!.width;
  expect(narrow).toBeLessThan(70);
  await expect(page.getByRole("button", { name: "Results", exact: true })).toBeVisible();   // icon with its name
  await expect(page.getByText("This scenario")).toBeHidden();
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

test("the results panel collapses to a strip and reopens", async ({ page }) => {
  const width = async () => (await page.getByTestId("results-panel").boundingBox())!.width;
  const wide = await width();
  await page.getByRole("button", { name: "Collapse results" }).click();
  expect(await width()).toBeLessThan(80);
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
