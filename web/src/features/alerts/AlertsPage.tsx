/** The alerts of the organisation and, for administrators, the rules that raise them. */
import { useTranslation } from "react-i18next";

import { useSession } from "../../auth/session";
import { AlertList } from "./AlertList";
import { Journal } from "./Journal";
import { RuleForm } from "./RuleForm";
import { RuleList } from "./RuleList";

/** Hiding a part only tidies the page: the server checks the role on every request. */
export function AlertsPage() {
  const { t } = useTranslation();
  const { data: session } = useSession();

  return (
    <>
      <h1>{t("alerts.title")}</h1>
      <p className="quiet">{t("alerts.simulated")}</p>
      <AlertList />
      {session?.role === "admin" && (
        <>
          <section className="chart" aria-labelledby="rules-title">
            <h2 id="rules-title">{t("alerts.rules")}</h2>
            <RuleForm />
            <RuleList />
          </section>
          <section className="chart" aria-labelledby="history-title">
            <h2 id="history-title">{t("alerts.history")}</h2>
            <Journal />
          </section>
        </>
      )}
    </>
  );
}
