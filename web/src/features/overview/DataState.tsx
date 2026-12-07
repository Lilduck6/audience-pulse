/** What to show while there are no figures. */
import { useTranslation } from "react-i18next";

type Props = { status: "loading" | "error" | "empty"; onRetry?: () => void };

/** Loading, failure (with a retry) or nothing to show, each announced to screen readers. */
export function DataState({ status, onRetry }: Props) {
  const { t } = useTranslation();
  if (status === "error") {
    return (
      <div className="state">
        <p role="alert">{t("overview.error")}</p>
        <button type="button" onClick={onRetry}>
          {t("app.retry")}
        </button>
      </div>
    );
  }
  return (
    <div className="state">
      <p role="status">{t(status === "loading" ? "app.loading" : "overview.empty")}</p>
      {status === "empty" && <p className="quiet">{t("overview.emptyHint")}</p>}
    </div>
  );
}
