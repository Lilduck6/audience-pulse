/** A small stand-in for the API, with the same status codes and error words. */
import { delay, http, HttpResponse } from "msw";

import type { Session } from "../api/types";
import { server } from "./server";

export const PASSWORD = "right-password"; // pragma: allowlist secret

const sessionOf = (org: string, orgName: string): Session => ({
  email: `admin@${org}.example`,
  role: "admin",
  organisation: { id: org, name: orgName },
  csrf_token: `csrf-${org}`,
});

const ACCOUNTS: Record<string, Session> = {
  "admin@boreal.example": sessionOf("boreal", "Groupe Boréal"),
  "admin@sextant.example": sessionOf("sextant", "Réseau Sextant"),
};
const CHANNELS: Record<string, string> = { boreal: "Azur", sextant: "Mistral" };

const refused = (status: number, detail: string) => HttpResponse.json({ detail }, { status });

/** Serve the fake API. `signedIn` is the e-mail of an already open session. */
export function fakeApi(signedIn: string | null = null) {
  const state = {
    current: signedIn ? (ACCOUNTS[signedIn] ?? null) : null,
    // Requests for channels wait on this, so a test can keep an answer in flight.
    metaGate: Promise.resolve(),
    signInElsewhere(email: string) {
      state.current = ACCOUNTS[email] ?? null;
    },
  };
  server.use(
    http.get("*/api/v1/auth/me", () =>
      state.current ? HttpResponse.json(state.current) : refused(401, "not_authenticated"),
    ),
    http.post("*/api/v1/auth/login", async ({ request }) => {
      const body = (await request.json()) as { email: string; password: string };
      const account = ACCOUNTS[body.email.trim().toLowerCase()];
      if (!account || body.password !== PASSWORD) return refused(401, "invalid_credentials");
      state.current = account;
      return HttpResponse.json(account);
    }),
    http.post("*/api/v1/auth/logout", ({ request }) => {
      if (!state.current) return refused(401, "not_authenticated");
      if (request.headers.get("x-csrf-token") !== state.current.csrf_token)
        return refused(403, "bad_csrf");
      state.current = null;
      return new HttpResponse(null, { status: 204 });
    }),
    http.get("*/api/v1/meta", async () => {
      const asked = state.current;
      await state.metaGate;
      await delay(0);
      if (!asked) return refused(401, "not_authenticated");
      const name = CHANNELS[asked.organisation.id] ?? "";
      return HttpResponse.json({
        channels: [{ id: name.toLowerCase(), name }],
        first_date: "2026-11-01",
        last_date: "2026-11-30",
        last_loaded_at: "2026-12-01T00:00:00Z",
      });
    }),
  );
  return state;
}
