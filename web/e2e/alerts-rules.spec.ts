/** An administrator creates a rule. Writes data: only on a disposable stack. */
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import { signIn, tabTo } from "./session";

test.skip(process.env.PULSE_E2E_WRITE !== "rules", "Writes data: set PULSE_E2E_WRITE=rules.");

test("an administrator creates a rule with the keyboard", async ({ page }) => {
  await signIn(page, "admin@boreal.example");
  await page.getByRole("link", { name: "Alerts", exact: true }).click();
  const rules = page.getByRole("region", { name: "Rules" });
  const history = page.getByRole("region", { name: "Latest changes" });
  await expect(rules.getByText("No rule yet.")).toBeVisible();

  await tabTo(page, rules.getByRole("combobox", { name: "Channel" }));
  await expect(rules.getByRole("combobox", { name: "Channel" })).toHaveValue("azur");
  await tabTo(page, rules.getByRole("spinbutton", { name: "Alert when the drop exceeds (%)" }));
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.type("25");
  await page.keyboard.press("Enter");

  await expect(rules.getByText("Azur 1 · 25%")).toBeVisible();
  await expect(
    history.getByText("admin@boreal.example created the rule Azur 1, 25%"),
  ).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});
