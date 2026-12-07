/** The only component that knows the drawing library. */
import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import {
  type EChartsCoreOption,
  type EChartsType,
  init,
  // Renamed: it registers chart parts and is not a React hook.
  use as register,
} from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";

// Only what the two charts need, to keep the download small.
register([LineChart, BarChart, GridComponent, TooltipComponent, SVGRenderer]);

/** Tell whether the person asked their system for less motion. */
const prefersLessMotion = () =>
  typeof window.matchMedia === "function" &&
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;

type Props = { option: EChartsCoreOption; label: string; height: number };

/**
 * Draw a chart that follows the size of its box. It is announced as an image with `label`; the
 * values themselves are given by a table next to it.
 */
export function EChart({ option, label, height }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<EChartsType>(null);

  useEffect(() => {
    if (!box.current) return;
    const instance = init(box.current, null, { renderer: "svg" });
    chart.current = instance;
    const observer =
      typeof ResizeObserver === "function"
        ? new ResizeObserver(() => {
            instance.resize();
          })
        : null;
    observer?.observe(box.current);
    return () => {
      observer?.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    chart.current?.setOption({ animation: !prefersLessMotion(), ...option }, { notMerge: true });
  }, [option]);

  // A change of height is seen by the observer above, which resizes the drawing.
  // Clipped sideways: a tooltip left open when the page narrows keeps its old position.
  return <div ref={box} role="img" aria-label={label} style={{ height, overflowX: "clip" }} />;
}
