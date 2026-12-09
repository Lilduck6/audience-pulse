import { http, HttpResponse } from "msw";
import { describe, expect, test } from "vitest";

import { server } from "../test/server";
import { apiFetch, setCsrfToken } from "./client";

describe("apiFetch", () => {
  test("says which session it holds on every request", async () => {
    const seen: (string | null)[] = [];
    server.use(
      http.all("*/api/probe", ({ request }) => {
        seen.push(request.headers.get("x-csrf-token"));
        return HttpResponse.json({});
      }),
    );
    setCsrfToken("token-1");

    await apiFetch("/api/probe");
    await apiFetch("/api/probe", { method: "POST" });
    setCsrfToken(null);
    await apiFetch("/api/probe");

    expect(seen).toEqual(["token-1", "token-1", null]);
  });

  test.each([
    ["an error word", () => HttpResponse.json({ detail: "nope" }, { status: 403 }), 403, "nope"],
    ["an HTML page", () => HttpResponse.html("<h1>502</h1>", { status: 502 }), 502, "invalid_response"],
    ["HTML with 200", () => HttpResponse.html("<p>hi</p>"), 200, "invalid_response"],
    ["no network", () => HttpResponse.error(), 0, "network_error"],
    [
      "validation details",
      () => HttpResponse.json({ detail: [{ type: "x" }] }, { status: 422 }),
      422,
      "request_failed",
    ],
  ])("reports %s as an ApiError", async (_, answer, status, detail) => {
    server.use(http.get("*/api/probe", answer));

    await expect(apiFetch("/api/probe")).rejects.toMatchObject({ status, detail });
  });

  test("returns nothing for 204", async () => {
    server.use(http.get("*/api/probe", () => new HttpResponse(null, { status: 204 })));

    await expect(apiFetch("/api/probe")).resolves.toBeUndefined();
  });
});
