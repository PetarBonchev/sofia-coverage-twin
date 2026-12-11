import { expect, test } from "@playwright/test";

test("the app loads and shows its name", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Sofia Coverage Twin" })).toBeVisible();
  const font = await page.evaluate(() => getComputedStyle(document.body).fontFamily);
  expect(font).toContain("Inter");
});
