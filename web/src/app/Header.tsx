/** The bar at the top of every signed-in page. */
import { useTranslation } from "react-i18next";
import { NavLink } from "react-router";

import type { Session } from "../api/types";
import { useLogout } from "../auth/session";
import { LanguageSwitch } from "./LanguageSwitch";

/** Product, organisation, pages, user, language and sign-out. */
export function Header({ session }: { session: Session }) {
  const { t } = useTranslation();
  const logout = useLogout();
  return (
    <header className="header">
      <span className="brand">{t("app.name")}</span>
      <span className="organisation">{session.organisation.name}</span>
      <nav className="pages" aria-label={t("nav.label")}>
        <NavLink to="/" end>
          {t("nav.overview")}
        </NavLink>
        <NavLink to="/alerts">{t("nav.alerts")}</NavLink>
      </nav>
      <span className="user">{session.email}</span>
      <LanguageSwitch />
      <button
        type="button"
        disabled={logout.isPending}
        onClick={() => {
          logout.mutate();
        }}
      >
        {t("header.signOut")}
      </button>
      {logout.isError && (
        <p role="alert" className="header-error">
          {t("header.signOutFailed")}
        </p>
      )}
    </header>
  );
}
