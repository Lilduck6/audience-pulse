/** What to show while there are no figures. */
import { useTranslation } from "react-i18next";

type Props = {
  status: "loading" | "error" | "empty";
  onRetry?: () => void;
  /** What failed or what is missing; by default, the overview's own words. */
  message?: string;
  hint?: string;
};

/** Loading, failure (with a retry) or nothing to show, each announced to screen readers. */
export function DataState({ status, onRetry, message, hint }: Props) {
  const { t } = useTranslation();
  if (status === "error") {
    return (
      <div className="state">
        <p role="alert">{message ?? t("overview.error")}</p>
        <button type="button" onClick={onRetry}>
          {t("app.retry")}
        </button>
      </div>
    );
  }
  return (
    <div className="state">
      <p role="status">
        {status === "loading" ? t("app.loading") : (message ?? t("overview.empty"))}
      </p>
      {status === "empty" && <p className="quiet">{hint ?? t("overview.emptyHint")}</p>}
    </div>
  );
}
