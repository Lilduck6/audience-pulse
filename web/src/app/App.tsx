/** The pages of the application. */
import { Outlet, Route, Routes } from "react-router";

import { LoginPage } from "../auth/LoginPage";
import { RequireSession } from "../auth/RequireSession";
import { useSession } from "../auth/session";
import { OverviewPage } from "../features/overview/OverviewPage";
import { Header } from "./Header";
import { NotFoundPage } from "./NotFoundPage";

/** The frame around signed-in pages. */
function Layout() {
  const { data: session } = useSession();
  if (!session) return null;
  return (
    <>
      <Header session={session} />
      {/* Another user means a new page: nothing on screen survives from the previous one. */}
      <main className="page" key={session.email}>
        <Outlet />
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
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
