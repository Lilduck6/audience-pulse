import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, test } from "vitest";

import { apiFetch, setCsrfToken } from "../api/client";
import { fakeApi, PASSWORD } from "../test/fakeApi";
import { renderApp } from "../test/renderApp";
import { server } from "../test/server";

const BOREAL = "admin@boreal.example";
const VIEW = "/?channel=azur&from=2026-11-01";

describe("signing in and out", () => {
  test("redirects to login and back to the requested view", async () => {
    fakeApi();
    const app = renderApp(VIEW);

    await screen.findByRole("button", { name: "Sign in" });
    expect(app.address()).toBe(`/login?next=${encodeURIComponent(VIEW)}`);
    await app.signIn(BOREAL, PASSWORD);

    expect(await screen.findByText("Groupe Boréal")).toBeInTheDocument();
    expect(app.address()).toBe(VIEW);
  });

  test("never follows a next address that leaves the application", async () => {
    fakeApi();
    const app = renderApp("/login?next=//exemple.org");

    await app.signIn(BOREAL, PASSWORD);

    await screen.findByText("Groupe Boréal");
    expect(app.address()).toBe("/");
  });

  test.each([
    ["a wrong password", BOREAL],
    ["an unknown e-mail", "nobody@boreal.example"],
  ])("shows the same message for %s", async (_, email) => {
    fakeApi();
    const app = renderApp("/login");

    await app.signIn(email, "wrong-password"); // pragma: allowlist secret

    expect(await screen.findByRole("alert")).toHaveTextContent("Wrong e-mail or password.");
  });

  test.each([
    [429, "Too many attempts. Wait 15 minutes, then try again."],
    [503, "Sign-in is unavailable. Try again in a moment."],
  ])("explains a %i answer", async (status, message) => {
    fakeApi();
    server.use(
      http.post("*/api/v1/auth/login", () => HttpResponse.json({ detail: "x" }, { status })),
    );
    const app = renderApp("/login");

    await app.signIn(BOREAL, PASSWORD);

    expect(await screen.findByRole("alert")).toHaveTextContent(message);
  });

  test("a 401 during use returns to login keeping the view", async () => {
    fakeApi(BOREAL);
    server.use(
      http.get("*/api/v1/meta", () =>
        HttpResponse.json({ detail: "not_authenticated" }, { status: 401 }),
      ),
    );
    const app = renderApp(VIEW);

    await screen.findByRole("button", { name: "Sign in" });

    expect(app.address()).toBe(`/login?next=${encodeURIComponent(VIEW)}`);
  });

  test("signing out goes to a bare login page", async () => {
    const api = fakeApi(BOREAL);
    const app = renderApp(VIEW);

    await app.user.click(await screen.findByRole("button", { name: "Sign out" }));

    await screen.findByRole("button", { name: "Sign in" });
    expect(app.address()).toBe("/login");
    expect(api.current).toBeNull();
  });

  test("a failed sign-out says so and does not pretend", async () => {
    fakeApi(BOREAL);
    server.use(http.post("*/api/v1/auth/logout", () => HttpResponse.error()));
    const app = renderApp("/");

    await app.user.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("You are still signed in.");
    expect(screen.getByText("Groupe Boréal")).toBeInTheDocument();
  });

  test("switching user never shows the previous organisation's data", async () => {
    const api = fakeApi(BOREAL);
    const app = renderApp("/");
    expect(await screen.findByText("Azur")).toBeInTheDocument();
    await app.user.click(screen.getByRole("button", { name: "Sign out" }));

    let release = () => {};
    api.metaGate = new Promise<void>((resolve) => {
      release = resolve;
    });
    await app.signIn("admin@sextant.example", PASSWORD);
    await screen.findByText("Réseau Sextant");

    // The new organisation's channels are still in flight: nothing old may fill the gap.
    expect(screen.queryByText("Azur")).not.toBeInTheDocument();
    expect(screen.queryByText("Groupe Boréal")).not.toBeInTheDocument();
    release();
    expect(await screen.findByText("Mistral")).toBeInTheDocument();
    expect(screen.queryByText("Azur")).not.toBeInTheDocument();
  });

  test("an unreachable server offers to retry", async () => {
    fakeApi(BOREAL);
    server.use(http.get("*/api/v1/auth/me", () => HttpResponse.error(), { once: true }));
    const app = renderApp("/");

    expect(await screen.findByRole("alert")).toHaveTextContent("The server cannot be reached.");
    await app.user.click(screen.getByRole("button", { name: "Try again" }));

    await waitFor(() => {
      expect(screen.getByText("Groupe Boréal")).toBeInTheDocument();
    });
  });

  test("the language can be switched", async () => {
    fakeApi();
    const app = renderApp("/login");

    await app.user.click(await screen.findByRole("button", { name: "FR" }));

    expect(screen.getByRole("button", { name: "Se connecter" })).toBeInTheDocument();
    expect(document.documentElement.lang).toBe("fr");
  });
});

describe("a session replaced in another tab", () => {
  test("sends no token once the server says nobody is signed in", async () => {
    fakeApi();
    let seen: string | null = "not asked";
    server.use(
      http.get("*/api/probe", ({ request }) => {
        seen = request.headers.get("x-csrf-token");
        return HttpResponse.json({});
      }),
    );
    setCsrfToken("token-of-a-session-that-ended");
    renderApp("/login");
    await screen.findByRole("button", { name: "Sign in" });

    // The sign-in page is shown while the server is still being asked: look again until it answered.
    await waitFor(async () => {
      await apiFetch("/api/probe");
      expect(seen).toBeNull();
    });
  });

  test("is noticed at the next reading, never mixing two organisations", async () => {
    const api = fakeApi(BOREAL);
    const app = renderApp("/");
    expect(await screen.findByText("Azur")).toBeInTheDocument();
    api.signInElsewhere("admin@sextant.example");

    await app.user.click(screen.getByRole("link", { name: "Alerts" }));

    expect(await screen.findByText("Réseau Sextant")).toBeInTheDocument();
    expect(
      await screen.findByRole("button", { name: "Deactivate the rule Mistral, 30%" }),
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(document.body).not.toHaveTextContent("Azur");
    });
    expect(screen.queryByText("Groupe Boréal")).not.toBeInTheDocument();
  });

  test("shows nothing of the old organisation while the new one is loading", async () => {
    const api = fakeApi(BOREAL);
    const app = renderApp("/");
    expect(await screen.findByText("Azur")).toBeInTheDocument();
    // The channels of the new organisation are slow: the old ones must not fill the gap.
    let release = () => {};
    api.metaGate = new Promise<void>((resolve) => {
      release = resolve;
    });
    api.signInElsewhere("admin@sextant.example");

    await app.user.click(screen.getByRole("link", { name: "Alerts" }));

    expect(await screen.findByText("Réseau Sextant")).toBeInTheDocument();
    expect(screen.queryByText("Azur")).not.toBeInTheDocument();
    release();
    expect(
      await screen.findByRole("button", { name: "Deactivate the rule Mistral, 30%" }),
    ).toBeInTheDocument();
  });

  test("reads nothing again until it knows the new session", async () => {
    const api = fakeApi(BOREAL);
    const app = renderApp("/");
    expect(await screen.findByText("Azur")).toBeInTheDocument();
    api.sessionDelay = 200;
    api.signInElsewhere("admin@sextant.example");

    await app.user.click(screen.getByRole("link", { name: "Alerts" }));

    expect(
      await screen.findByRole("button", { name: "Deactivate the rule Mistral, 30%" }),
    ).toBeInTheDocument();
    // Each reading of the page may be refused once: never the same one again and again.
    expect(api.staleReadings.length).toBeGreaterThan(0);
    expect(api.staleReadings).toHaveLength(new Set(api.staleReadings).size);
  });

  test("keeps the same page working after the same account signed in anew", async () => {
    const api = fakeApi(BOREAL);
    const app = renderApp("/");
    const channel = await screen.findByRole("combobox", { name: "Channel" });
    await screen.findByText("2,500");
    api.signInAgainElsewhere();

    await app.user.selectOptions(channel, "azur");

    expect(await screen.findByText("1,500")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(await screen.findByRole("combobox", { name: "Channel" })).toHaveValue("azur");
  });

  test("reads again by itself when the same account signed in anew", async () => {
    const api = fakeApi(BOREAL);
    const app = renderApp("/");
    expect(await screen.findByText("Azur")).toBeInTheDocument();
    api.signInAgainElsewhere();

    await app.user.click(screen.getByRole("link", { name: "Alerts" }));

    expect(await screen.findByRole("table", { name: "Audience alerts" })).toBeInTheDocument();
    expect(
      await screen.findByRole("button", { name: "Deactivate the rule Azur, 25%" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  test("is noticed at sign-out, which then works", async () => {
    const api = fakeApi(BOREAL);
    const app = renderApp("/");
    expect(await screen.findByText("Azur")).toBeInTheDocument();
    // The same browser signed in as someone else elsewhere: our CSRF token is now stale.
    api.signInElsewhere("admin@sextant.example");

    await app.user.click(screen.getByRole("button", { name: "Sign out" }));

    expect(await screen.findByText("Réseau Sextant")).toBeInTheDocument();
    expect(await screen.findByText("Mistral")).toBeInTheDocument();
    expect(screen.queryByText("Azur")).not.toBeInTheDocument();
    await app.user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeInTheDocument();
  });
});
