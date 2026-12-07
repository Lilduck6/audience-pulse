/** The address leads nowhere. */
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

/** Say so and offer the way back. */
export function NotFoundPage() {
  const { t } = useTranslation();
  return (
    <>
      <h1>{t("notFound.title")}</h1>
      <p>
        <Link to="/">{t("notFound.back")}</Link>
      </p>
    </>
  );
}
