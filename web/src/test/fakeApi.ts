/** A small stand-in for the API, with the same status codes and error words. */
import { delay, http, HttpResponse } from "msw";

import type { Alert, JournalEntry, Overview, Rule, Session } from "../api/types";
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
  "analyst@boreal.example": {
    ...sessionOf("boreal", "Groupe Boréal"),
    email: "analyst@boreal.example",
    role: "analyst",
  },
  "admin@sextant.example": sessionOf("sextant", "Réseau Sextant"),
};
const CHANNELS: Record<string, string> = { boreal: "Azur", sextant: "Mistral" };

const refused = (status: number, detail: string) => HttpResponse.json({ detail }, { status });

/** One alert of a channel; two rules on a channel can raise two on the same day. */
const alertOf = (ruleId: string, channel: string, dropPercent: number): Alert => ({
  rule_id: ruleId,
  date: "2026-12-01",
  channel_id: channel.toLowerCase(),
  channel_name: channel,
  drop_percent: dropPercent,
  average_audience: 612000,
  reference_audience: 1020000,
  drop: 0.4,
});

const ruleOf = (id: string, channel: string, dropPercent: number): Rule => ({
  id,
  channel_id: channel.toLowerCase(),
  channel_name: channel,
  drop_percent: dropPercent,
  active: true,
});

let entries = 0;
const entryOf = (org: string, action: JournalEntry["action"], rule: Rule): JournalEntry => ({
  id: `entry-${String((entries += 1))}`,
  at: "2026-12-02T08:00:00Z",
  actor: `admin@${org}.example`,
  action,
  channel_id: rule.channel_id,
  channel_name: rule.channel_name,
  drop_percent: rule.drop_percent,
});

/** The alerts, rules and history of both organisations, new for every test. */
function alertData() {
  const boreal = ruleOf("b1", "Azur", 25);
  const sextant = ruleOf("s1", "Mistral", 30);
  return {
    alerts: {
      boreal: [alertOf("b1", "Azur", 25), alertOf("b0", "Azur", 10)],
      sextant: [alertOf("s1", "Mistral", 30)],
    } as Record<string, Alert[]>,
    rules: { boreal: [boreal], sextant: [sextant] } as Record<string, Rule[]>,
    journal: {
      boreal: [entryOf("boreal", "created", boreal)],
      sextant: [entryOf("sextant", "created", sextant)],
    } as Record<string, JournalEntry[]>,
  };
}

/** An overview answer; a channel has its own figures and a market share. */
export function overviewOf(query: Partial<Overview>, averageAudience?: number): Overview {
  const channel = query.channel ?? null;
  return {
    from: query.from ?? "2026-11-03",
    to: query.to ?? "2026-11-30",
    channel,
    kpis: {
      average_audience: averageAudience ?? (channel ? 1500 : 2500),
      market_share: channel ? 0.3 : null,
      hours_viewed: 92000,
      live_hours: 72000,
      replay_hours: 20000,
    },
    daily: [],
    ranking: [],
  };
}

/** Serve the fake API. `signedIn` is the e-mail of an already open session. */
export function fakeApi(signedIn: string | null = null) {
  const state = {
    current: signedIn ? (ACCOUNTS[signedIn] ?? null) : null,
    // Requests for channels wait on this, so a test can keep an answer in flight.
    metaGate: Promise.resolve(),
    // The query string of every overview request, in order.
    overviewQueries: [] as string[],
    ...alertData(),
    // MongoDB down: alerts, history and changes of rules are refused.
    storageDown: false,
    // "METHOD /path" of every request about alerts, in order.
    alertRequests: [] as string[],
    signInElsewhere(email: string) {
      state.current = ACCOUNTS[email] ?? null;
    },
    // The path of every reading refused because it named another session.
    staleReadings: [] as string[],
    // How long "who am I" takes to answer, in milliseconds.
    sessionDelay: 0,
    // The same account signs in again elsewhere: only the session, and so its token, is new.
    signInAgainElsewhere() {
      if (state.current) state.current = { ...state.current, csrf_token: "csrf-renewed" };
    },
  };
  /** A page that names a session the browser no longer holds is refused. */
  const stale = (request: Request) => {
    const sent = request.headers.get("x-csrf-token");
    const refusing = request.method === "GET" && sent !== null && sent !== state.current?.csrf_token;
    if (refusing) state.staleReadings.push(new URL(request.url).pathname);
    return refusing;
  };
  /** The checks of the API, in its order: session, role, token. */
  const guard = (request: Request, { admin = false, write = false } = {}) => {
    state.alertRequests.push(`${request.method} ${new URL(request.url).pathname}`);
    const user = state.current;
    if (!user) return { refusal: refused(401, "not_authenticated") };
    if (stale(request)) return { refusal: refused(409, "session_changed") };
    if (admin && user.role !== "admin") return { refusal: refused(403, "forbidden") };
    if (write && request.headers.get("x-csrf-token") !== user.csrf_token)
      return { refusal: refused(403, "bad_csrf") };
    return { org: user.organisation.id, actor: user.email };
  };
  const record = (org: string, actor: string, action: JournalEntry["action"], rule: Rule) => {
    state.journal[org] = [{ ...entryOf(org, action, rule), actor }, ...(state.journal[org] ?? [])];
  };
  let created = 0;
  server.use(
    http.get("*/api/v1/alerts", ({ request }) => {
      const { refusal, org = "" } = guard(request);
      if (refusal) return refusal;
      if (state.storageDown) return refused(503, "alerts_unavailable");
      return HttpResponse.json(state.alerts[org] ?? []);
    }),
    http.get("*/api/v1/alert-rules", ({ request }) => {
      const { refusal, org = "" } = guard(request, { admin: true });
      return refusal ?? HttpResponse.json(state.rules[org] ?? []);
    }),
    http.get("*/api/v1/alert-journal", ({ request }) => {
      const { refusal, org = "" } = guard(request, { admin: true });
      if (refusal) return refusal;
      if (state.storageDown) return refused(503, "alerts_unavailable");
      return HttpResponse.json(state.journal[org] ?? []);
    }),
    http.post("*/api/v1/alert-rules", async ({ request }) => {
      const { refusal, org = "", actor = "" } = guard(request, { admin: true, write: true });
      if (refusal) return refusal;
      const body = (await request.json()) as { channel: string; drop_percent: number };
      const name = CHANNELS[org] ?? "";
      if (body.channel !== name.toLowerCase()) return refused(422, "unknown_channel");
      if (state.storageDown) return refused(503, "alerts_unavailable");
      const rules = state.rules[org] ?? [];
      if (rules.some((r) => r.channel_id === body.channel && r.drop_percent === body.drop_percent))
        return refused(409, "duplicate_rule");
      created += 1;
      const rule = ruleOf(`new-${String(created)}`, name, body.drop_percent);
      state.rules[org] = [...rules, rule];
      record(org, actor, "created", rule);
      return HttpResponse.json(rule, { status: 201 });
    }),
    http.patch("*/api/v1/alert-rules/:id", async ({ request, params }) => {
      const { refusal, org = "", actor = "" } = guard(request, { admin: true, write: true });
      if (refusal) return refusal;
      if (state.storageDown) return refused(503, "alerts_unavailable");
      const rule = state.rules[org]?.find((r) => r.id === params.id);
      if (!rule) return refused(404, "unknown_rule");
      const { active } = (await request.json()) as { active: boolean };
      if (rule.active !== active) record(org, actor, active ? "activated" : "deactivated", rule);
      rule.active = active;
      return HttpResponse.json(rule);
    }),
    http.delete("*/api/v1/alert-rules/:id", ({ request, params }) => {
      const { refusal, org = "", actor = "" } = guard(request, { admin: true, write: true });
      if (refusal) return refusal;
      if (state.storageDown) return refused(503, "alerts_unavailable");
      const rule = state.rules[org]?.find((r) => r.id === params.id);
      if (!rule) return refused(404, "unknown_rule");
      state.rules[org] = (state.rules[org] ?? []).filter((r) => r !== rule);
      record(org, actor, "deleted", rule);
      return new HttpResponse(null, { status: 204 });
    }),
    http.get("*/api/v1/auth/me", async () => {
      await delay(state.sessionDelay);
      return state.current ? HttpResponse.json(state.current) : refused(401, "not_authenticated");
    }),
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
    http.get("*/api/v1/overview", ({ request }) => {
      if (!state.current) return refused(401, "not_authenticated");
      if (stale(request)) return refused(409, "session_changed");
      const query = new URL(request.url).searchParams;
      state.overviewQueries.push(query.toString());
      return HttpResponse.json(
        overviewOf({ from: query.get("from"), to: query.get("to"), channel: query.get("channel") }),
      );
    }),
    http.get("*/api/v1/meta", async ({ request }) => {
      if (state.current && stale(request)) return refused(409, "session_changed");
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
