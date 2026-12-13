// P5-05: the top strip (core/view/layout rule 4, core/view/time-scale rule 6).
import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/");
});

test("view and service dropdowns open, mark the selection and switch", async ({ page }) => {
  const strip = page.getByTestId("top-strip");
  const left = await page.getByTestId("view-dropdown").boundingBox();
  const right = await page.getByTestId("limit-box").boundingBox();
  expect(left!.x).toBeLessThan(right!.x);                                       // dropdowns left, limit right

  await page.getByRole("button", { name: "View: Streets" }).click();
  const list = page.getByRole("listbox", { name: "View" });
  await expect(list.getByRole("option")).toHaveText([/Streets/, /Areas/, /Population/, /Routes/]);
  await expect(list.getByRole("option", { selected: true })).toHaveText(/Streets/);
  await page.screenshot({ path: "../board/shots/P5-05/view-open.png" });
  await list.getByRole("option", { name: /Areas/ }).click();
  await expect(list).toBeHidden();
  await expect(strip.getByRole("button", { name: "View: Areas" })).toBeVisible();

  await page.getByRole("button", { name: /^View: .* · Ambulance$/ }).click();
  await page.getByRole("listbox", { name: "Service" }).getByRole("option", { name: /Fire/ }).click();
  await expect(strip.getByRole("button", { name: /^View: .* · Fire$/ })).toBeVisible();
  await expect(page.getByTestId("limit-box")).toContainText("10 min");

  // Escape closes an open list
  await page.getByRole("button", { name: /^View: .* · Fire$/ }).click();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("listbox")).toBeHidden();
});

test("the limit box shows the scale and changes the limit as a scenario change", async ({ page }) => {
  const box = page.getByTestId("limit-box");
  await expect(box).toContainText("Limit");
  await expect(box).toContainText("8 min");
  await expect(box.getByTestId("scale-step")).toHaveCount(20);
  await page.screenshot({ path: "../board/shots/P5-05/strip.png" });
  await page.getByRole("button", { name: "Change the time limit" }).click();
  await page.getByLabel("Limit in minutes").fill("15");
  await page.getByRole("button", { name: "Apply" }).click();
  await expect(box).toContainText("15 min");
  await expect(page.getByText("1 change")).toBeVisible();
  await page.getByRole("button", { name: /Undo/ }).click();
  await expect(box).toContainText("8 min");
});
