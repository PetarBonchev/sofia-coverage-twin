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

test("full screen hides everything but the map and its controls, restore brings it back", async ({ page }) => {
  await page.screenshot({ path: "../board/shots/P5-02/layout.png" });
  await page.getByRole("button", { name: "Full screen" }).click();
  for (const id of ["left-panel", "results-panel", "top-strip", "action-bar"]) {
    await expect(page.getByTestId(id)).toHaveCount(0);
  }
  await expect(page.getByTestId("map-controls")).toBeVisible();
  const map = (await page.getByTestId("map-canvas").boundingBox())!;
  expect(map.width).toBe(1280);
  await page.screenshot({ path: "../board/shots/P5-02/full-screen.png" });
  await page.getByRole("button", { name: "Show panels" }).click();
  await expect(page.getByTestId("left-panel")).toBeVisible();
  await expect(page.getByTestId("results-panel")).toBeVisible();
  await expect(page.getByTestId("action-bar")).toBeVisible();
});

test("results expand opens the full results screen", async ({ page }) => {
  await page.getByRole("button", { name: "Open full results" }).click();
  await expect(page.getByTestId("full-results")).toBeVisible();
  await page.getByRole("button", { name: "Back to map" }).click();
  await expect(page.getByTestId("map-canvas")).toBeVisible();
});

test("the action bar hides and comes back", async ({ page }) => {
  await page.getByRole("button", { name: "Hide action bar" }).click();
  await expect(page.getByTestId("action-bar")).toHaveCount(0);
  await page.getByRole("button", { name: "Show action bar" }).click();
  await expect(page.getByTestId("action-bar")).toBeVisible();
});

test("a phone gets the larger-screen notice", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await expect(page.getByRole("alert")).toContainText("larger screen");
});
