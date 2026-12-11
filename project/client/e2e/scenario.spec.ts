// End to end against the running API (docker compose up).
import { expect, test } from "@playwright/test";

let created: string[] = [];
test.afterEach(async ({ request }) => {
  const all = (await (await request.get("/api/v1/scenarios")).json()).scenarios as { id: string; name: string }[];
  for (const s of all.filter((x) => created.includes(x.name))) await request.delete(`/api/v1/scenarios/${s.id}`);
  created = [];
});

test("edit time and weather, undo, save, and open the saved scenario again", async ({ page, request }) => {
  const name = `E2E ${Date.now()}`;
  created.push(name);
  await page.goto("/");
  const list = page.getByTestId("scenario-list");

  await list.getByRole("button", { name: /Live weather/ }).click();
  await page.getByRole("radio", { name: "Snow" }).check();
  await list.getByRole("button", { name: /Snow/ }).click();             // close the editor

  await list.getByRole("button").first().click();                       // time row
  await page.getByLabel("Date").fill("2027-01-15");
  await page.getByLabel("Hour").selectOption("08");
  await expect(list).toContainText("Fri 15 Jan 2027, 08:00");
  await expect(list).toContainText("workday");

  await page.getByLabel("Hour").selectOption("09");
  await page.keyboard.press("Control+z");                                // undo by key
  await expect(list).toContainText("08:00");
  await page.getByRole("button", { name: /Redo/ }).click();
  await expect(list).toContainText("09:00");
  await page.getByRole("button", { name: /Undo/ }).click();

  await page.getByLabel("Scenario name").fill(name);
  await page.screenshot({ path: "../board/shots/P6-05/editing.png" });
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("✓ Saved")).toBeVisible();

  // stored on the server as edited
  const saved = (await (await request.get("/api/v1/scenarios")).json()).scenarios.find((s: { name: string }) => s.name === name);
  expect(saved.scenario.weather).toBe("snow");
  expect(saved.scenario.time).toBe("2027-01-15T08:00:00+02:00");

  // new scenario, then open the saved one from the picker
  await page.getByRole("toolbar").getByRole("button", { name: /^Scenario/ }).click();
  await page.getByRole("button", { name: /New scenario/ }).click();
  await expect(list).toContainText("Live weather");
  await page.getByRole("toolbar").getByRole("button", { name: /^Scenario/ }).click();
  await page.screenshot({ path: "../board/shots/P6-05/picker.png" });
  await page.getByRole("button", { name: new RegExp(name) }).click();
  await expect(list).toContainText("Snow");
  await expect(list).toContainText("Fri 15 Jan 2027, 08:00");
  await expect(page.getByLabel("Scenario name")).toHaveValue(name);
});
