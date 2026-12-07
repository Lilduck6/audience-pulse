/** The sign-in screen. */
import { type SyntheticEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, useSearchParams } from "react-router";

import { ApiError } from "../api/client";
import { LanguageSwitch } from "../app/LanguageSwitch";
import { safeNext } from "./safeNext";
import { useLogin, useSession } from "./session";

/** Which message explains a failed attempt. */
function failureKey(error: Error) {
  const status = error instanceof ApiError ? error.status : 0;
  if (status === 401 || status === 422) return "login.invalid";
  if (status === 429) return "login.tooMany";
  return "login.unavailable";
}

/** Ask for an e-mail and a password, then go to the view that was requested. */
export function LoginPage() {
  const { t } = useTranslation();
  const [params] = useSearchParams();
  const session = useSession();
  const login = useLogin();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  if (session.data) return <Navigate to={safeNext(params.get("next"))} replace />;

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    login.mutate({ email, password });
  };

  return (
    <div className="login">
      <section className="login-intro">
        <p className="brand">{t("app.name")}</p>
        <p className="login-pitch">{t("login.pitch")}</p>
        <p className="login-fictional">{t("app.fictional")}</p>
      </section>
      <main className="login-main">
        <LanguageSwitch />
        <form className="login-form" onSubmit={submit}>
          <h1>{t("login.title")}</h1>
          <label htmlFor="email">{t("login.email")}</label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            required
            maxLength={254}
            value={email}
            onChange={(event) => {
              setEmail(event.target.value);
            }}
          />
          <label htmlFor="password">{t("login.passcode")}</label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            maxLength={128}
            value={password}
            onChange={(event) => {
              setPassword(event.target.value);
            }}
          />
          {login.isError && (
            <p role="alert" className="error">
              {t(failureKey(login.error))}
            </p>
          )}
          <button type="submit" className="primary" disabled={login.isPending}>
            {t(login.isPending ? "login.submitting" : "login.submit")}
          </button>
        </form>
      </main>
    </div>
  );
}
