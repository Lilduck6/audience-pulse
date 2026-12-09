import { screen, waitFor, within } from "@testing-library/react";
import { delay, http, HttpResponse } from "msw";
import { describe, expect, test, vi } from "vitest";

import { fakeApi } from "../../test/fakeApi";
import { renderApp } from "../../test/renderApp";
import { server } from "../../test/server";

const ADMIN = "admin@boreal.example";
const ANALYST = "analyst@boreal.example";

const section = (name: string) => screen.findByRole("region", { name });
const alertTable = () => screen.findByRole("table", { name: "Audience alerts" });
const rules = () => section("Rules");
const history = () => section("Latest changes");

/** Fill the threshold and send the form. */
async function createRule(app: ReturnType<typeof renderApp>, percent: string) {
  const field = await screen.findByLabelText("Alert when the drop exceeds (%)");
  await app.user.clear(field);
  await app.user.type(field, percent);
  const send = screen.getByRole("button", { name: "Create rule" });
  await waitFor(() => {
    expect(send).toBeEnabled();
  });
  await app.user.click(send);
}

describe("the alerts page", () => {
  test("shows an analyst the alerts, and no rules or history", async () => {
    const api = fakeApi(ANALYST);
    renderApp("/alerts");

    const table = await alertTable();

    expect(screen.getByRole("heading", { level: 1, name: "Audience alerts" })).toBeInTheDocument();
    expect(table).toHaveTextContent("1 Dec 2026");
    expect(table).toHaveTextContent("612,000");
    expect(table).toHaveTextContent("1,020,000");
    expect(table).toHaveTextContent("-40%");
    expect(screen.queryByRole("heading", { name: "Rules" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Latest changes" })).not.toBeInTheDocument();
    expect(new Set(api.alertRequests)).toEqual(new Set(["GET /api/v1/alerts"]));
  });

  test("says that the figures, drops included, are invented", async () => {
    fakeApi(ANALYST);
    renderApp("/alerts");

    expect(
      await screen.findByText("All figures are invented, including the drops that raise alerts."),
    ).toBeInTheDocument();
  });

  test("links each alert to the overview of that day", async () => {
    fakeApi(ADMIN);
    renderApp("/alerts");

    const links = within(await alertTable()).getAllByRole("link", { name: /View this day/ });

    expect(links[0]).toHaveAttribute("href", "/?from=2026-12-01&to=2026-12-01&channel=azur");
  });

  test("lists two alerts of the same day", async () => {
    fakeApi(ADMIN);
    renderApp("/alerts");

    const rows = within(await alertTable()).getAllByRole("row");

    expect(rows).toHaveLength(3);
  });

  test("lets an administrator create a rule and see it in the history", async () => {
    fakeApi(ADMIN);
    const app = renderApp("/alerts");

    await createRule(app, "40");

    expect(await within(await rules()).findByText(/Azur · 40%/)).toBeInTheDocument();
    expect(
      await within(await history()).findByText(/admin@boreal\.example created the rule Azur, 40%/),
    ).toBeInTheDocument();
  });

  test("says that a rule already exists, and keeps the form", async () => {
    fakeApi(ADMIN);
    const app = renderApp("/alerts");

    await createRule(app, "25");

    expect(await screen.findByRole("alert")).toHaveTextContent("This rule already exists.");
    expect(screen.getByLabelText("Alert when the drop exceeds (%)")).toHaveValue(25);
  });

  test("says nothing was changed when the storage is unavailable", async () => {
    const api = fakeApi(ADMIN);
    const app = renderApp("/alerts");
    await within(await rules()).findByText(/Azur · 25%/);
    api.storageDown = true;

    await createRule(app, "40");

    expect(await screen.findByText(/Nothing was changed\./)).toBeInTheDocument();
    expect(within(await rules()).queryByText(/Azur · 40%/)).not.toBeInTheDocument();
  });

  test("says that the alerts are busy, not that the storage is down", async () => {
    fakeApi(ADMIN);
    server.use(
      http.post("*/api/v1/alert-rules", () =>
        HttpResponse.json({ detail: "alerts_busy" }, { status: 503 }),
      ),
    );
    const app = renderApp("/alerts");

    await createRule(app, "40");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The alerts are busy with other requests. Nothing was changed: try again.",
    );
  });

  test("shows two identical changes made in the same millisecond", async () => {
    fakeApi(ADMIN);
    const line = {
      at: "2026-12-02T08:00:00Z",
      actor: ADMIN,
      action: "deleted",
      channel_id: "azur",
      channel_name: "Azur",
      drop_percent: 25,
    };
    server.use(
      http.get("*/api/v1/alert-journal", () =>
        HttpResponse.json([
          { ...line, id: "one" },
          { ...line, id: "two" },
        ]),
      ),
    );
    const complaints = vi.spyOn(console, "error").mockImplementation(() => undefined);
    renderApp("/alerts");

    expect(await within(await history()).findAllByRole("listitem")).toHaveLength(2);
    // React complains on the console when two lines of a list claim the same key.
    expect(complaints).not.toHaveBeenCalled();
    complaints.mockRestore();
  });

  test("does not send a rule twice while the answer is on its way", async () => {
    fakeApi(ADMIN);
    let sent = 0;
    server.use(
      http.post("*/api/v1/alert-rules", async () => {
        sent += 1;
        await delay(200);
        return HttpResponse.json({ detail: "duplicate_rule" }, { status: 409 });
      }),
    );
    const app = renderApp("/alerts");
    await createRule(app, "40");

    await app.user.click(screen.getByRole("button", { name: "Create rule" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("This rule already exists.");
    expect(sent).toBe(1);
  });

  test("deactivates, reactivates and deletes a rule", async () => {
    const api = fakeApi(ADMIN);
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    const app = renderApp("/alerts");
    const list = await rules();

    await app.user.click(
      await within(list).findByRole("button", { name: "Deactivate the rule Azur, 25%" }),
    );
    await app.user.click(
      await within(list).findByRole("button", { name: "Activate the rule Azur, 25%" }),
    );
    await within(list).findByRole("button", { name: "Deactivate the rule Azur, 25%" });
    await app.user.click(within(list).getByRole("button", { name: "Delete the rule Azur, 25%" }));

    // Refusing the confirmation sends nothing.
    expect(confirm).toHaveBeenCalledWith("Delete this rule?");
    expect(api.alertRequests).not.toContain("DELETE /api/v1/alert-rules/b1");

    confirm.mockReturnValue(true);
    await app.user.click(within(list).getByRole("button", { name: "Delete the rule Azur, 25%" }));

    expect(await within(list).findByText("No rule yet.")).toBeInTheDocument();
    expect(
      await within(await history()).findByText(/deleted the rule Azur, 25%/),
    ).toBeInTheDocument();
    confirm.mockRestore();
  });

  test("lets a rule already deleted elsewhere disappear", async () => {
    const api = fakeApi(ADMIN);
    const app = renderApp("/alerts");
    const list = await rules();
    const button = await within(list).findByRole("button", {
      name: "Deactivate the rule Azur, 25%",
    });
    api.rules.boreal = [];

    await app.user.click(button);

    expect(await within(list).findByText("No rule yet.")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  test("offers to retry the alerts while the rules stay usable", async () => {
    fakeApi(ADMIN);
    server.use(
      http.get(
        "*/api/v1/alerts",
        () => HttpResponse.json({ detail: "alerts_unavailable" }, { status: 503 }),
        { once: true },
      ),
    );
    const app = renderApp("/alerts");

    expect(await screen.findByRole("alert")).toHaveTextContent("The alerts could not be loaded.");
    expect(await within(await rules()).findByText(/Azur · 25%/)).toBeInTheDocument();

    await app.user.click(screen.getByRole("button", { name: "Try again" }));

    expect(await alertTable()).toBeInTheDocument();
  });

  test("says when there is no alert yet", async () => {
    const api = fakeApi(ADMIN);
    api.alerts.boreal = [];
    renderApp("/alerts");

    expect(await screen.findByText("No alert yet.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  test("never shows the previous organisation after a change of account", async () => {
    const api = fakeApi(ADMIN);
    const app = renderApp("/alerts");
    const button = await screen.findByRole("button", { name: "Deactivate the rule Azur, 25%" });
    await alertTable();
    // The same browser signed in as someone else elsewhere: our CSRF token is now stale.
    api.signInElsewhere("admin@sextant.example");

    await app.user.click(button);

    expect(await screen.findByText("Réseau Sextant")).toBeInTheDocument();
    expect(
      await screen.findByRole("button", { name: "Deactivate the rule Mistral, 30%" }),
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(document.body).not.toHaveTextContent("Azur");
    });
    expect(api.rules.sextant?.[0]?.active).toBe(true);
  });

  test("is reached from the header, which links to both pages", async () => {
    fakeApi(ADMIN);
    const app = renderApp("/alerts");
    const pages = await screen.findByRole("navigation", { name: "Pages" });

    expect(within(pages).getByRole("link", { name: "Alerts" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    await app.user.click(within(pages).getByRole("link", { name: "Overview" }));

    expect(
      await screen.findByRole("heading", { level: 1, name: "Audience overview" }),
    ).toBeInTheDocument();
    expect(app.address()).toBe("/");
  });
});
