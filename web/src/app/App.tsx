/** The pages of the application. */
import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { Outlet, Route, Routes } from "react-router";

import { LoginPage } from "../auth/LoginPage";
import { RequireSession } from "../auth/RequireSession";
import { useSession } from "../auth/session";
import { AlertsPage } from "../features/alerts/AlertsPage";
import { Header } from "./Header";
import { NotFoundPage } from "./NotFoundPage";

// The charts are large: fetched once signed in, not by the sign-in page.
const OverviewPage = lazy(async () => ({
  default: (await import("../features/overview/OverviewPage")).OverviewPage,
}));

/** The frame around signed-in pages. */
function Layout() {
  const { t } = useTranslation();
  const { data: session } = useSession();
  if (!session) return null;
  return (
    <>
      <Header session={session} />
      {/* Another user means a new page: nothing on screen survives from the previous one. */}
      <main className="page" key={session.email}>
        <Suspense fallback={<p role="status">{t("app.loading")}</p>}>
          <Outlet />
        </Suspense>
      </main>
    </>
  );
}

/** Sign-in is public; everything else needs a session. */
export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireSession />}>
        <Route element={<Layout />}>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/alerts" element={<AlertsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
