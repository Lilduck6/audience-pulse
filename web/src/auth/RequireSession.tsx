/** Show the page only to a signed-in user. */
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Navigate, Outlet, useLocation } from "react-router";

import { leftByChoice, useSession } from "./session";

/** Send anyone else to the sign-in page, remembering what they asked for. */
export function RequireSession() {
  const { t } = useTranslation();
  const client = useQueryClient();
  const { pathname, search } = useLocation();
  const session = useSession();

  if (session.data === undefined) {
    if (!session.isError) return <p role="status">{t("app.loading")}</p>;
    return (
      <div className="notice">
        <p role="alert">{t("app.unreachable")}</p>
        <button type="button" onClick={() => void session.refetch()}>
          {t("app.retry")}
        </button>
      </div>
    );
  }
  if (session.data === null) {
    const view = pathname + search;
    const keep = !leftByChoice(client) && view !== "/";
    return <Navigate to={keep ? `/login?next=${encodeURIComponent(view)}` : "/login"} replace />;
  }
  return <Outlet />;
}
