import { afterAll, beforeAll, describe, expect, test } from "vitest";

import { formatDay, formatInt, formatPercent } from "./format";

describe("formatting", () => {
  const zone = process.env.TZ;
  beforeAll(() => {
    // West of Greenwich, a date read as local time would slip to the previous day.
    process.env.TZ = "America/Los_Angeles";
  });
  afterAll(() => {
    process.env.TZ = zone;
  });

  test("writes a day as that day in any time zone", () => {
    expect(formatDay("2026-11-01", "fr")).toBe("1 nov. 2026");
    expect(formatDay("2026-11-01", "en")).toBe("1 Nov 2026");
  });

  test("groups thousands the way each language does", () => {
    expect(formatInt(1500, "en")).toBe("1,500");
    expect(formatInt(1500, "fr")).toMatch(/^1\s500$/);
  });

  test("writes a ratio as a percentage with at most one decimal", () => {
    expect(formatPercent(0.3, "en")).toBe("30%");
    expect(formatPercent(0.31214, "en")).toBe("31.2%");
    expect(formatPercent(0.3, "fr")).toMatch(/^30\s%$/);
  });
});
