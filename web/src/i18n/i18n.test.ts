import { describe, expect, test } from "vitest";

import en from "./en.json";
import fr from "./fr.json";
import { createI18n, detectLanguage, LANGUAGE_KEY } from "./index";

/** Every leaf key of a translation file, as dotted paths. */
function keys(node: object, prefix = ""): string[] {
  return Object.entries(node).flatMap(([key, value]) =>
    typeof value === "string" ? [prefix + key] : keys(value as object, `${prefix}${key}.`),
  );
}

describe("languages", () => {
  test("French and English have the same keys", () => {
    expect(keys(fr).sort()).toEqual(keys(en).sort());
  });

  test.each([
    ["fr", ["en-GB"], "fr"],
    [null, ["fr-FR", "en"], "fr"],
    [null, ["de-DE"], "en"],
    ["xx", ["fr"], "fr"],
    [null, [], "en"],
  ])("picks the stored %s or the browser's %j", (stored, browser, expected) => {
    expect(detectLanguage(stored, browser)).toBe(expected);
  });

  test("the page language and the stored choice follow a change", async () => {
    const i18n = createI18n("en");
    expect(document.documentElement.lang).toBe("en");

    await i18n.changeLanguage("fr");

    expect(document.documentElement.lang).toBe("fr");
    expect(localStorage.getItem(LANGUAGE_KEY)).toBe("fr");
  });
});
