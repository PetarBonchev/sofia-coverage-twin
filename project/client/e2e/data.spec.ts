import { expect, test } from "@playwright/test";

test("the Data section shows the age of each data group", async ({ page }) => {
  await page.goto("/");
  const ages = page.getByTestId("data-ages");
  await expect(ages).toContainText("Roads");
  await expect(ages).toContainText("Weather");
  await expect(ages).toContainText("Population");
  await page.getByTestId("left-panel").screenshot({ path: "../board/shots/P7-01/data-ages.png" });
});
