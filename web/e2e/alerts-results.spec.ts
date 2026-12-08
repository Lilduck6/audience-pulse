/**
 * What each account sees once a day with a simulated incident has been added.
 * Needs the rule of alerts-rules.spec.ts and the `advance` command, on a disposable stack.
 */
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import { signIn } from "./session";

test.skip(process.env.PULSE_E2E_WRITE !== "results", "Needs data: set PULSE_E2E_WRITE=results.");

test("an analyst sees the alert and opens that day", async ({ page }) => {
  await signIn(page, "analyst@boreal.example");
  await page.goto("/alerts");
  const alert = page.getByRole("row", { name: /1 Dec 2026.*Azur 1/ });
  await expect(alert).toBeVisible();
  await expect(page.getByRole("region", { name: "Rules" })).toHaveCount(0);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  await alert.getByRole("link", { name: /View this day/ }).click();

  await expect(page).toHaveURL(/from=2026-12-01&to=2026-12-01&channel=azur/);
  await expect(page.getByTestId("kpis")).toBeVisible();
});

test("the other organisation sees no alert", async ({ page }) => {
  await signIn(page, "analyst@sextant.example");
  await page.goto("/alerts");

  await expect(page.getByText("No alert yet.")).toBeVisible();
  await expect(page.getByText("Azur 1")).toHaveCount(0);
});

test("the other organisation's administrator sees no rule and no change", async ({ page }) => {
  await signIn(page, "admin@sextant.example");
  await page.goto("/alerts");

  // Wait for the three answers before looking for what must not be there.
  await expect(page.getByText("No alert yet.")).toBeVisible();
  await expect(page.getByText("No rule yet.")).toBeVisible();
  await expect(page.getByText("No change yet.")).toBeVisible();
  await expect(page.getByText("Azur 1")).toHaveCount(0);
  await expect(page.getByText("admin@boreal.example")).toHaveCount(0);
});
