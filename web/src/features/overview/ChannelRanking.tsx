/** The organisation's channels, largest audience first. */
import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import type { RankingEntry } from "../../api/types";
import { EChart } from "../../charts/EChart";
import { AXIS_LABEL, INK, MUTED, SERIES, TEXT, TOOLTIP } from "../../charts/theme";
import { formatCompact, formatInt, formatPercent } from "../../i18n/format";
import { DataTable } from "./DataTable";

/** What to draw: one bar per channel, the others muted when one is selected. */
function rankingOption(
  ranking: RankingEntry[],
  names: string[],
  selected: string | null,
  language: string,
) {
  return {
    textStyle: TEXT,
    grid: { left: 8, right: 56, top: 4, bottom: 4 },
    tooltip: {
      ...TOOLTIP,
      trigger: "item",
      valueFormatter: (value: number) => formatInt(value, language),
    },
    xAxis: { type: "value", show: false },
    yAxis: {
      type: "category",
      // The first of the list at the top.
      inverse: true,
      data: names,
      axisLabel: { ...AXIS_LABEL, color: INK },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    series: [
      {
        type: "bar",
        barMaxWidth: 24,
        data: ranking.map((entry) => ({
          value: entry.average_audience,
          itemStyle: {
            color: selected === null || entry.channel_id === selected ? SERIES : MUTED,
            borderRadius: [0, 4, 4, 0],
          },
        })),
        label: {
          show: true,
          position: "right",
          color: INK,
          formatter: ({ value }: { value: number }) => formatCompact(value, language),
        },
      },
    ],
  };
}

type Props = { ranking: RankingEntry[]; selected: string | null; language: string };

/** The bars and their table. The selected channel is named as such, not only coloured. */
export function ChannelRanking({ ranking, selected, language }: Props) {
  const { t } = useTranslation();
  const names = useMemo(
    () =>
      ranking.map((entry) =>
        entry.channel_id === selected
          ? t("overview.selected", { name: entry.name })
          : entry.name,
      ),
    [ranking, selected, t],
  );
  const option = useMemo(
    () => rankingOption(ranking, names, selected, language),
    [ranking, names, selected, language],
  );
  if (ranking.length === 0) return null;
  return (
    <section className="chart">
      <h2>{t("overview.rankingTitle")}</h2>
      <EChart option={option} label={t("overview.rankingTitle")} height={ranking.length * 44 + 8} />
      <details>
        <summary>{t("overview.viewData")}</summary>
        <DataTable
          caption={t("overview.rankingTitle")}
          columns={[t("overview.channel"), t("overview.averageAudience"), t("overview.marketShare")]}
          rows={ranking.map((entry, index) => [
            names[index] ?? entry.name,
            formatInt(entry.average_audience, language),
            entry.market_share === null ? "—" : formatPercent(entry.market_share, language),
          ])}
        />
      </details>
    </section>
  );
}
