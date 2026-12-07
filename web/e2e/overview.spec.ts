import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Locator, type Page } from "@playwright/test";

/** Sign in using the password supplied to the local demonstration stack. */
async function signIn(page: Page, email: string) {
  const password = process.env.PULSE_DEMO_PASSWORD;
  if (!password) throw new Error("Set PULSE_DEMO_PASSWORD before running the browser tests.");
  await page.goto("/");
  await page.getByLabel("E-mail").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByTestId("kpis")).toBeVisible();
}

/** Follow the actual tab order until the target is focused. */
async function tabTo(page: Page, target: Locator) {
  for (let step = 0; step < 30; step++) {
    await page.keyboard.press("Tab");
    if (await target.evaluate((node) => node === document.activeElement)) return;
  }
  await expect(target).toBeFocused();
}

test("a link restores the same indicators in another tab", async ({ page, context }) => {
  await signIn(page, "analyst@boreal.example");
  await page.getByRole("combobox", { name: "Channel", exact: true }).selectOption("azur");
  await expect(page).toHaveURL(/channel=azur/);
  const kpis = page.getByTestId("kpis");
  await expect(kpis).toContainText("%");
  const values = await kpis.innerText();
  const other = await context.newPage();
  await other.goto(page.url());
  await expect(other.getByTestId("kpis")).toHaveText(values, { useInnerText: true });
});

test("a foreign channel is removed from the URL and view", async ({ page }) => {
  await signIn(page, "analyst@sextant.example");
  await page.goto("/?channel=azur");
  await expect(page.getByTestId("kpis")).toBeVisible();
  await expect(page).not.toHaveURL(/channel=azur/);
  await expect(page.getByRole("option", { name: "Azur 1" })).toHaveCount(0);
  // Nowhere else either: header, charts or their tables.
  await expect(page.getByText("Azur 1")).toHaveCount(0);
});

test("login and overview pass automated accessibility checks", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByLabel("E-mail")).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await signIn(page, "analyst@boreal.example");
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});

test("keyboard reaches the channel filter and opens its data table", async ({ page }) => {
  await signIn(page, "analyst@boreal.example");
  await tabTo(page, page.getByRole("combobox", { name: "Channel", exact: true }));
  await tabTo(page, page.locator("summary").first());
  await page.keyboard.press("Enter");
  await expect(page.getByRole("table").first()).toBeVisible();
});
