import { render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

import { EChart } from "./EChart";

const chart = vi.hoisted(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }));
vi.mock("echarts/core", () => ({ use: vi.fn(), init: vi.fn(() => chart) }));

let resized: () => void;
const disconnect = vi.fn();

beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(callback: () => void) {
        resized = callback;
      }
      observe() {}
      disconnect = disconnect;
    },
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
});

const option = { series: [] };

describe("EChart", () => {
  test("draws the option, follows its size and releases everything on removal", () => {
    const view = render(<EChart option={option} label="A chart" height={200} />);
    expect(chart.setOption).toHaveBeenCalledWith(
      { animation: true, series: [] },
      { notMerge: true },
    );

    resized();
    expect(chart.resize).toHaveBeenCalledOnce();

    view.unmount();
    expect(disconnect).toHaveBeenCalledOnce();
    expect(chart.dispose).toHaveBeenCalledOnce();
  });

  test("never lets a tooltip left behind by a resize widen the page", () => {
    const view = render(<EChart option={option} label="A chart" height={200} />);

    expect(view.getByRole("img").style.overflowX).toBe("clip");
  });

  test("does not animate for someone who asked for less motion", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({
      matches: query === "(prefers-reduced-motion: reduce)",
    }));

    render(<EChart option={option} label="A chart" height={200} />);

    expect(chart.setOption).toHaveBeenCalledWith(
      { animation: false, series: [] },
      { notMerge: true },
    );
  });
});
