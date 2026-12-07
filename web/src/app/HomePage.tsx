/** First screen after signing in. The audience figures replace this list next. */
import { useTranslation } from "react-i18next";

import { useMeta } from "../api/queries";

/** The channels of the signed-in organisation. */
export function HomePage() {
  const { t } = useTranslation();
  const meta = useMeta();
  return (
    <>
      <h1>{t("home.title")}</h1>
      {meta.isPending && <p role="status">{t("app.loading")}</p>}
      {meta.isError && (
        <div className="notice">
          <p role="alert">{t("home.error")}</p>
          <button type="button" onClick={() => void meta.refetch()}>
            {t("app.retry")}
          </button>
        </div>
      )}
      {meta.data?.channels.length === 0 && <p>{t("home.empty")}</p>}
      <ul className="channels">
        {meta.data?.channels.map((channel) => <li key={channel.id}>{channel.name}</li>)}
      </ul>
    </>
  );
}
