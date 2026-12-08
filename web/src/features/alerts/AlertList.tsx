/** The organisation's alerts, most recent first. */
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { useAlerts } from "../../api/alerts";
import type { Alert } from "../../api/types";
import { toSearchParams } from "../../filters/filters";
import { formatDay, formatInt, formatPercent } from "../../i18n/format";
import { DataState } from "../overview/DataState";

/** One alert, with a link to the overview of that day and channel. */
function AlertRow({ alert, language }: { alert: Alert; language: string }) {
  const { t } = useTranslation();
  const day = formatDay(alert.date, language);
  const view = toSearchParams({ from: alert.date, to: alert.date, channel: alert.channel_id });
  return (
    <tr>
      <th scope="row">{day}</th>
      <td className="words">{alert.channel_name}</td>
      <td>{formatInt(alert.average_audience, language)}</td>
      <td>{formatInt(alert.reference_audience, language)}</td>
      <td>{formatPercent(-alert.drop, language)}</td>
      <td>
        <Link to={`/?${view.toString()}`}>
          {t("alerts.view")}
          {/* Every row has the same words: a screen reader also hears which day. */}
          <span className="visually-hidden">{`: ${alert.channel_name}, ${day}`}</span>
        </Link>
      </td>
    </tr>
  );
}

/** Loading, failure, nothing yet, or the table. */
export function AlertList() {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? "en";
  const alerts = useAlerts();

  if (alerts.isError)
    return (
      <DataState
        status="error"
        message={t("alerts.error")}
        onRetry={() => void alerts.refetch()}
      />
    );
  if (!alerts.data) return <DataState status="loading" />;
  if (alerts.data.length === 0)
    return <DataState status="empty" message={t("alerts.empty")} hint={t("alerts.emptyHint")} />;

  const columns = ["date", "channel", "audience", "reference", "drop", "details"];
  return (
    <div className="chart alert-list">
      <div className="table-scroll" role="region" aria-label={t("alerts.title")} tabIndex={0}>
        <table>
          <caption className="visually-hidden">{t("alerts.title")}</caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column} scope="col" className={column === "channel" ? "words" : undefined}>
                  {t(`alerts.${column}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {alerts.data.map((alert) => (
              // Two rules can raise an alert on the same day: the rule is part of the key.
              <AlertRow
                key={`${alert.rule_id}-${alert.date}`}
                alert={alert}
                language={language}
              />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
