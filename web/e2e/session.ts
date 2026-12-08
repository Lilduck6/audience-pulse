/** Steps shared by the browser journeys. */
import { expect, type Locator, type Page } from "@playwright/test";

/** Sign in using the password supplied to the local demonstration stack. */
export async function signIn(page: Page, email: string) {
  const password = process.env.PULSE_DEMO_PASSWORD;
  if (!password) throw new Error("Set PULSE_DEMO_PASSWORD before running the browser tests.");
  await page.goto("/");
  await page.getByLabel("E-mail").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByTestId("kpis")).toBeVisible();
}

/** Follow the actual tab order until the target is focused. */
export async function tabTo(page: Page, target: Locator) {
  for (let step = 0; step < 30; step++) {
    await page.keyboard.press("Tab");
    if (await target.evaluate((node) => node === document.activeElement)) return;
  }
  await expect(target).toBeFocused();
}
