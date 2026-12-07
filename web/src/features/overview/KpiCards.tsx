/** The three indicators of the period. */
import { useTranslation } from "react-i18next";

import type { Kpis } from "../../api/types";
import { formatInt, formatPercent } from "../../i18n/format";

/** Average audience, share (for one channel only) and hours viewed. */
export function KpiCards({ kpis }: { kpis: Kpis }) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? "en";
  return (
    <dl className="kpis" data-testid="kpis">
      <div>
        <dt>{t("overview.averageAudience")}</dt>
        <dd className="figure">{formatInt(kpis.average_audience, language)}</dd>
        <dd className="quiet">{t("overview.averageAudienceHint")}</dd>
      </div>
      <div>
        <dt>{t("overview.marketShare")}</dt>
        <dd className="figure">
          {kpis.market_share === null ? "—" : formatPercent(kpis.market_share, language)}
        </dd>
        <dd className="quiet">
          {t(kpis.market_share === null ? "overview.shareNeedsChannel" : "overview.shareHint")}
        </dd>
      </div>
      <div>
        <dt>{t("overview.hoursViewed")}</dt>
        <dd className="figure">{formatInt(kpis.hours_viewed, language)}</dd>
        <dd className="quiet">
          {t("overview.hoursSplit", {
            live: formatInt(kpis.live_hours, language),
            replay: formatInt(kpis.replay_hours, language),
          })}
        </dd>
      </div>
    </dl>
  );
}
