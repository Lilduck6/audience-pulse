/** Who changed which rule, newest first. */
import { useTranslation } from "react-i18next";

import { useJournal } from "../../api/alerts";
import { formatDateTime } from "../../i18n/format";
import { DataState } from "../overview/DataState";

/** Loading, failure, nothing yet, or one line per change. */
export function Journal() {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? "en";
  const history = useJournal();

  if (history.isError)
    return (
      <DataState
        status="error"
        message={t("alerts.historyError")}
        onRetry={() => void history.refetch()}
      />
    );
  if (!history.data) return <DataState status="loading" />;
  if (history.data.length === 0) return <p className="quiet">{t("alerts.noChanges")}</p>;

  return (
    <ol className="history">
      {history.data.map((entry) => (
        <li key={`${entry.at}-${entry.action}-${entry.channel_id}-${String(entry.drop_percent)}`}>
          <time dateTime={entry.at}>{formatDateTime(entry.at, language)}</time>
          <span>
            {t(`alerts.${entry.action}`, {
              actor: entry.actor,
              channel: entry.channel_name,
              percent: entry.drop_percent,
            })}
          </span>
        </li>
      ))}
    </ol>
  );
}
