/** The audience of the organisation's channels over a period. */
import { useTranslation } from "react-i18next";

import { useMeta, useOverview } from "../../api/queries";
import { useFilters } from "../../filters/useFilters";
import { formatDay } from "../../i18n/format";
import { ChannelRanking } from "./ChannelRanking";
import { DailyChart } from "./DailyChart";
import { DataState } from "./DataState";
import { FiltersBar } from "./FiltersBar";
import { KpiCards } from "./KpiCards";

/** Filters above; indicators, daily curve and ranking below. */
export function OverviewPage() {
  const { t, i18n } = useTranslation();
  const meta = useMeta();
  const [filters, setFilters] = useFilters(meta.data?.channels.map((c) => c.id) ?? [], meta.isSuccess);
  const overview = useOverview(filters, meta.isSuccess);
  const data = overview.data;
  const language = i18n.resolvedLanguage ?? "en";
  const busy = overview.isPlaceholderData || (overview.isFetching && !overview.isPending);

  const results = () => {
    if (meta.isError) return <DataState status="error" onRetry={() => void meta.refetch()} />;
    if (overview.isError)
      return <DataState status="error" onRetry={() => void overview.refetch()} />;
    if (!data) return <DataState status="loading" />;
    if (!data.kpis) return <DataState status="empty" />;
    return (
      <>
        <KpiCards kpis={data.kpis} />
        <DailyChart daily={data.daily} language={language} />
        {/* The channel of the figures on screen, which may lag behind the filter. */}
        <ChannelRanking ranking={data.ranking} selected={data.channel} language={language} />
      </>
    );
  };

  return (
    <>
      <h1>{t("overview.title")}</h1>
      {meta.data && (
        <FiltersBar
          meta={meta.data}
          filters={filters}
          shown={{ from: data?.from ?? null, to: data?.to ?? null }}
          onChange={setFilters}
        />
      )}
      {data?.from && data.to && (
        <p className="period quiet">
          {`${formatDay(data.from, language)} – ${formatDay(data.to, language)}`}
        </p>
      )}
      <div className="results" data-testid="results" aria-busy={busy}>
        {results()}
      </div>
    </>
  );
}
