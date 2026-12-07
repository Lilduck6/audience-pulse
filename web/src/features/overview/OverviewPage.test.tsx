import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { delay, http, HttpResponse } from "msw";
import { describe, expect, test } from "vitest";

import { fakeApi, overviewOf } from "../../test/fakeApi";
import { renderApp } from "../../test/renderApp";
import { server } from "../../test/server";

const BOREAL = "admin@boreal.example";

const kpis = () => screen.findByTestId("kpis");

/** A promise the test resolves when it chooses. */
function gate() {
  let open = () => {};
  const closed = new Promise<void>((resolve) => {
    open = resolve;
  });
  return { closed, open };
}

describe("the overview", () => {
  test("shows loading, then the indicators of the channel", async () => {
    fakeApi(BOREAL);
    renderApp("/?channel=azur");
    expect(await screen.findByText("Loading…")).toHaveAttribute("role", "status");

    const block = await kpis();

    expect(block).toHaveTextContent("1,500");
    expect(block).toHaveTextContent("30%");
    expect(block).toHaveTextContent("92,000");
    expect(block).toHaveTextContent("72,000 live");
    expect(block).toHaveTextContent("20,000 replay");
    expect(screen.getByText("3 Nov 2026 – 30 Nov 2026")).toBeInTheDocument();
  });

  test("shows a dash and a hint when no channel is selected", async () => {
    fakeApi(BOREAL);
    renderApp("/");

    const block = await kpis();

    expect(block).toHaveTextContent("2,500");
    expect(block).toHaveTextContent("—");
    expect(block).toHaveTextContent("Select a channel to see its share.");
  });

  test("shows the empty state", async () => {
    fakeApi(BOREAL);
    server.use(
      http.get("*/api/v1/overview", () =>
        HttpResponse.json({ ...overviewOf({}), kpis: null }),
      ),
    );
    renderApp("/");

    expect(await screen.findByText("No data for this period.")).toBeInTheDocument();
    expect(screen.queryByTestId("kpis")).not.toBeInTheDocument();
  });

  test.each([
    ["a 500", () => HttpResponse.json({ detail: "boom" }, { status: 500 })],
    ["a network error", () => HttpResponse.error()],
    ["an HTML page", () => HttpResponse.html("<h1>Bad gateway</h1>")],
  ])("offers to retry after %s", async (_, answer) => {
    fakeApi(BOREAL);
    server.use(http.get("*/api/v1/overview", answer, { once: true }));
    const app = renderApp("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("The figures could not be loaded.");

    await app.user.click(screen.getByRole("button", { name: "Try again" }));

    expect(await kpis()).toHaveTextContent("2,500");
  });

  test("offers to retry when the channel list fails", async () => {
    fakeApi(BOREAL);
    server.use(http.get("*/api/v1/meta", () => HttpResponse.error(), { once: true }));
    const app = renderApp("/");

    await app.user.click(await screen.findByRole("button", { name: "Try again" }));

    expect(await kpis()).toHaveTextContent("2,500");
  });

  test("writes each filter change in the URL", async () => {
    fakeApi(BOREAL);
    const app = renderApp("/");
    await kpis();

    await app.user.selectOptions(screen.getByLabelText("Channel"), "azur");
    expect(app.address()).toBe("/?channel=azur");
    await waitFor(() => {
      expect(screen.getByLabelText("From")).toHaveValue("2026-11-03");
    });
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-11-10" } });
    // The end date on screen stays: what is shown is what is asked.
    expect(app.address()).toBe("/?from=2026-11-10&to=2026-11-30&channel=azur");
    await app.user.click(screen.getByRole("button", { name: "Reset" }));
    expect(app.address()).toBe("/");
  });

  test("drops the end date when the new start is after it", async () => {
    fakeApi(BOREAL);
    const app = renderApp("/?from=2026-11-01&to=2026-11-05");
    await kpis();

    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-11-20" } });

    expect(app.address()).toBe("/?from=2026-11-20");
  });

  test("waits for a whole year before applying a typed date", async () => {
    fakeApi(BOREAL);
    const app = renderApp("/?from=2026-11-01&to=2026-11-05");
    await kpis();

    // What a date field reports after the first digit of the year.
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "0002-11-05" } });

    expect(app.address()).toBe("/?from=2026-11-01&to=2026-11-05");
    expect(screen.getByLabelText("To")).toHaveValue("0002-11-05");
  });

  test("never asks for figures before the channels are known, nor for an unknown one", async () => {
    const api = fakeApi(BOREAL);
    const channels = gate();
    api.metaGate = channels.closed;
    renderApp("/?channel=mistral");
    await screen.findByText("Groupe Boréal");
    await delay(30);
    expect(api.overviewQueries).toEqual([]);

    channels.open();
    await kpis();

    expect(api.overviewQueries).toEqual([""]);
  });

  test("keeps the latest filter result when an older answer arrives last", async () => {
    fakeApi(BOREAL);
    const slow = gate();
    server.use(
      http.get("*/api/v1/overview", async ({ request }) => {
        const query = new URL(request.url).searchParams;
        const channel = query.get("channel");
        if (channel && !query.get("from")) {
          await slow.closed;
          return HttpResponse.json(overviewOf({ channel }, 1111));
        }
        return HttpResponse.json(overviewOf({ channel }, channel ? 2222 : 3333));
      }),
    );
    const app = renderApp("/");
    expect(await kpis()).toHaveTextContent("3,333");

    await app.user.selectOptions(screen.getByLabelText("Channel"), "azur");
    // While the new figures are on their way the old ones stay, marked as busy.
    expect(screen.getByTestId("results")).toHaveAttribute("aria-busy", "true");
    expect(await kpis()).toHaveTextContent("3,333");
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-11-10" } });
    await waitFor(() => {
      expect(screen.getByTestId("kpis")).toHaveTextContent("2,222");
    });
    slow.open();
    await delay(30);

    expect(screen.getByTestId("kpis")).toHaveTextContent("2,222");
    expect(screen.getByTestId("results")).toHaveAttribute("aria-busy", "false");
  });

  test("formats the figures in French once the language changes", async () => {
    fakeApi(BOREAL);
    const app = renderApp("/?channel=azur");
    const block = await kpis();

    await app.user.click(screen.getByRole("button", { name: "FR" }));

    expect(within(block).getByText(/^1\s500$/)).toBeInTheDocument();
    expect(within(block).getByText(/^30\s%$/)).toBeInTheDocument();
    expect(screen.getByText("3 nov. 2026 – 30 nov. 2026")).toBeInTheDocument();
  });

  test("says when a page does not exist", async () => {
    fakeApi(BOREAL);
    const app = renderApp("/nowhere");

    await app.user.click(await screen.findByRole("link", { name: "Back to the overview" }));

    expect(app.address()).toBe("/");
    expect(await kpis()).toBeInTheDocument();
  });
});
