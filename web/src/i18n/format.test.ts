import { afterAll, beforeAll, describe, expect, test } from "vitest";

import {
  formatCompact,
  formatDateTime,
  formatDay,
  formatInt,
  formatPercent,
  formatTick,
} from "./format";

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

  test("writes an instant in the reader's own time zone", () => {
    // 18:02 in Greenwich is 10:02 in Los Angeles.
    expect(formatDateTime("2026-12-07T18:02:00Z", "en")).toMatch(/^7 Dec 2026\D+10:02$/);
    expect(formatDateTime("2026-12-07T18:02:00Z", "fr")).toMatch(/^7 déc\. 2026\D+10:02$/);
  });

  test("groups thousands the way each language does", () => {
    expect(formatInt(1500, "en")).toBe("1,500");
    expect(formatInt(1500, "fr")).toMatch(/^1\s500$/);
  });

  test("shortens large numbers for chart axes", () => {
    expect(formatCompact(1_500_000, "en")).toBe("1.5M");
    expect(formatCompact(1_500_000, "fr")).toMatch(/^1,5\sM$/);
    expect(formatCompact(0, "en")).toBe("0");
  });

  test("labels a chart tick with the year only when the period spans several", () => {
    expect(formatTick("2026-11-01", "en", false)).toBe("1 Nov");
    expect(formatTick("2026-11-01", "en", true)).toBe("Nov 2026");
  });

  test("writes a ratio as a percentage with at most one decimal", () => {
    expect(formatPercent(0.3, "en")).toBe("30%");
    expect(formatPercent(0.31214, "en")).toBe("31.2%");
    expect(formatPercent(0.3, "fr")).toMatch(/^30\s%$/);
  });
});
