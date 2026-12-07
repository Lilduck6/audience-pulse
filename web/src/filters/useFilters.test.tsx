import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, useLocation } from "react-router";
import { describe, expect, test } from "vitest";

import { useFilters } from "./useFilters";

/** The hook and the address it reads, mounted at a given URL. */
function mount(url: string, channelIds: readonly string[]) {
  const wrapper = ({ children }: { children: ReactNode }) => (
    <MemoryRouter initialEntries={[url]}>{children}</MemoryRouter>
  );
  return renderHook(() => ({ filters: useFilters(channelIds), search: useLocation().search }), {
    wrapper,
  });
}

describe("useFilters", () => {
  test("changes one filter and keeps the others in the URL", () => {
    const { result } = mount("/?channel=alpha&from=2026-11-01", ["alpha"]);

    act(() => {
      result.current.filters[1]({ to: "2026-11-02" });
    });

    expect(result.current.search).toBe("?from=2026-11-01&to=2026-11-02&channel=alpha");
  });

  test("removes a channel that is not in the list, and keeps the rest of the URL", () => {
    const { result } = mount("/?from=2026-11-01&channel=foreign", ["alpha"]);

    expect(result.current.search).toBe("?from=2026-11-01");
  });

  test("keeps the channel of the URL while the channel list has not arrived", () => {
    const { result } = mount("/?channel=alpha", []);
    expect(result.current.filters[0].channel).toBeNull();

    act(() => {
      result.current.filters[1]({ from: "2026-11-01" });
    });

    expect(result.current.search).toBe("?from=2026-11-01&channel=alpha");
  });
});
