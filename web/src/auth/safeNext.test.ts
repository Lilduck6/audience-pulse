import { describe, expect, test } from "vitest";

import { safeNext } from "./safeNext";

describe("safeNext", () => {
  test.each([
    null,
    "",
    "https://exemple.org",
    "//exemple.org",
    "/\\exemple.org",
    "/\t/exemple.org",
    "/..//exemple.org",
    "javascript:alert(1)",
    "/login",
    "/login?next=/",
  ])("falls back to / for %j", (raw) => {
    expect(safeNext(raw)).toBe("/");
  });

  test("keeps an internal view", () => {
    expect(safeNext("/?channel=azur&from=2026-11-01")).toBe("/?channel=azur&from=2026-11-01");
  });
});
