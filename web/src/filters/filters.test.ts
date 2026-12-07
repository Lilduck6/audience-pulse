import { describe, expect, test } from "vitest";

import { parseFilters, toSearchParams } from "./filters";

const ids = ["alpha", "beta"];
const parse = (query: string) => parseFilters(new URLSearchParams(query), ids);
const none = { from: null, to: null, channel: null };

describe("filters from the URL", () => {
  test.each([
    "from=2026-13-45",
    "from=2026-02-30",
    "from=yesterday",
    "from=0000-01-01",
    "to=2026-1-5",
    "channel=nope",
    "from=",
  ])("falls back to default for %s", (query) => {
    expect(parse(query)).toEqual(none);
  });

  test("keeps valid values", () => {
    expect(parse("from=2026-11-01&to=2026-11-02&channel=beta")).toEqual({
      from: "2026-11-01",
      to: "2026-11-02",
      channel: "beta",
    });
  });

  test("drops both dates when reversed", () => {
    expect(parse("from=2026-11-02&to=2026-11-01&channel=beta")).toEqual({
      ...none,
      channel: "beta",
    });
  });

  test("takes the first of a repeated parameter", () => {
    expect(parse("channel=alpha&channel=beta").channel).toBe("alpha");
  });

  test("writes only what is set", () => {
    expect(toSearchParams({ ...none, to: "2026-11-02" }).toString()).toBe("to=2026-11-02");
  });
});
