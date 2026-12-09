# 0002: Server-side sessions, not tokens readable by the browser

Date: 2026-12-07. Status: accepted.

## Context

The web app and the API are served from the same origin. A user must be able to sign out and be
sure the access is gone.

## Decision

- The browser holds a random token in an `HttpOnly`, `SameSite=Lax` cookie, `Secure` unless
  explicitly turned off for local HTTP. Scripts cannot read it.
- Over HTTPS the cookie is named `__Host-pulse_session`, so the browser refuses one planted by
  another subdomain. The prefix needs `Secure`, so local HTTP uses the plain name.
- The database stores only its SHA-256. Sessions last 8 hours. They are deleted on sign-out, on
  signing in again from the same browser, and when the account's password or role changes.
- One password for all demonstration accounts is accepted only with `PULSE_LOCAL_DEMO=true`.
  Anywhere else each account needs its own, so that one organisation's password does not open
  the other.
- Passwords are hashed with Argon2id. An unknown e-mail is checked against a dummy hash, and
  both failures answer the same.
- Routes that change something require the `X-CSRF-Token` header. Sign-in only accepts a JSON
  body, which a cross-site form cannot send.
- The page sends that token with every reading too. A reading whose token is not the session's is
  refused (409), so a tab left open cannot show the next account's figures under the previous
  name. The header never chooses what is read: the cookie alone does, and a reading without the
  header is still answered. `GET /api/v1/auth/me` is always answered.
- After 5 failed attempts in 15 minutes for one (e-mail, IP address) pair, the answer is 429.
  The attempt is recorded before the password is checked, so parallel guesses cannot slip
  through.

A signed token (JWT) was rejected: revoking it needs a server-side list anyway.

## Known limits

- Trying one password on many e-mails from one address is not limited.
- Someone who can use many addresses can keep guessing one account. Someone behind the same
  address as a user (same office) can block that user for 15 minutes.
- The client address is only meaningful because the API trusts the proxy headers from our own
  proxy and no other: its address is fixed in `docker-compose.yml` and in `api/Dockerfile`.
  Changing one means changing the other.
- The authentication tables (`user_account`, `session`, `login_failure`) have no row-level
  security: they are read before the organisation is known. An SQL injection would expose password
  hashes. Queries are parameterised.
- No self-service password change, no reset, no second factor. The owner changes a password by
  loading again with new values.
- The check of the published example value stops that one known string, not weak passwords in
  general.
