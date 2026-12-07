/** Average audience day by day. */
import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import type { DailyPoint } from "../../api/types";
import { EChart } from "../../charts/EChart";
import { AXIS_LABEL, GRID, SERIES, TEXT, TOOLTIP } from "../../charts/theme";
import { formatCompact, formatDay, formatInt, formatTick } from "../../i18n/format";
import { DataTable } from "./DataTable";

/** What to draw: one line from zero, so that heights compare honestly. */
function dailyOption(daily: DailyPoint[], language: string) {
  const severalYears = daily[0]?.date.slice(0, 4) !== daily.at(-1)?.date.slice(0, 4);
  return {
    textStyle: TEXT,
    // Room on the right for half of the last date, which is centred on the end of the line.
    grid: { left: 8, right: 36, top: 12, bottom: 8 },
    tooltip: {
      ...TOOLTIP,
      trigger: "axis",
      valueFormatter: (value: number) => formatInt(value, language),
    },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: daily.map((point) => formatDay(point.date, language)),
      axisLabel: {
        ...AXIS_LABEL,
        hideOverlap: true,
        formatter: (_: string, index: number) =>
          formatTick(daily[index]?.date ?? "", language, severalYears),
      },
      axisLine: { lineStyle: { color: GRID } },
      axisTick: { show: false },
    },
    yAxis: {
      type: "value",
      axisLabel: { ...AXIS_LABEL, formatter: (value: number) => formatCompact(value, language) },
      splitLine: { lineStyle: { color: GRID } },
    },
    series: [
      {
        type: "line",
        data: daily.map((point) => point.average_audience),
        color: SERIES,
        lineStyle: { width: 2 },
        symbol: "circle",
        symbolSize: 8,
        // A single day makes no line: show its point.
        showSymbol: daily.length === 1,
      },
    ],
  };
}

/** The curve and its table. */
export function DailyChart({ daily, language }: { daily: DailyPoint[]; language: string }) {
  const { t } = useTranslation();
  const option = useMemo(() => dailyOption(daily, language), [daily, language]);
  const first = daily[0];
  const last = daily.at(-1);
  if (!first || !last) return null;
  const label = t("overview.dailyLabel", {
    from: formatDay(first.date, language),
    to: formatDay(last.date, language),
  });
  return (
    <section className="chart">
      <h2>{t("overview.dailyTitle")}</h2>
      <EChart option={option} label={label} height={280} />
      <details>
        <summary>{t("overview.viewData")}</summary>
        <DataTable
          caption={t("overview.dailyTitle")}
          columns={[t("overview.date"), t("overview.averageAudience")]}
          rows={daily.map((point) => [
            formatDay(point.date, language),
            formatInt(point.average_audience, language),
          ])}
        />
      </details>
    </section>
  );
}
