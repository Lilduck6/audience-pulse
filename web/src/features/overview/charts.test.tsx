import { render, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import type { ReactNode } from "react";
import { I18nextProvider } from "react-i18next";
import { beforeEach, describe, expect, test, vi } from "vitest";

import type { RankingEntry } from "../../api/types";
import { createI18n, type Language } from "../../i18n";
import { fakeApi, overviewOf } from "../../test/fakeApi";
import { renderApp } from "../../test/renderApp";
import { server } from "../../test/server";
import { ChannelRanking } from "./ChannelRanking";
import { DailyChart } from "./DailyChart";

type Drawn = {
  label: string;
  option: {
    series: { showSymbol?: boolean }[];
    yAxis: { data?: string[] };
    tooltip: { confine?: boolean };
  };
};

// The drawing library is replaced: these tests look at what it is asked to draw.
const drawn = vi.hoisted(() => [] as unknown[]);
vi.mock("../../charts/EChart", () => ({
  EChart: (props: { label: string }) => {
    drawn.push(props);
    return <div role="img" aria-label={props.label} />;
  },
}));
const lastDrawn = () => drawn.at(-1) as Drawn;

const mount = (node: ReactNode, language: Language = "en") =>
  render(<I18nextProvider i18n={createI18n(language)}>{node}</I18nextProvider>);

const DAILY = [
  { date: "2026-11-01", average_audience: 2000 },
  { date: "2026-11-02", average_audience: 3000 },
];
const RANKING: RankingEntry[] = [
  { channel_id: "delta", name: "Delta", average_audience: 3000, market_share: 0.31214 },
  { channel_id: "alpha", name: "Alpha", average_audience: 1500, market_share: null },
];

/** The text of every body row of the only table on screen, cell by cell. */
const bodyRows = () =>
  within(screen.getByRole("table"))
    .getAllByRole("row")
    .slice(1)
    .map((row) => Array.from(row.children, (cell) => cell.textContent));

beforeEach(() => {
  drawn.length = 0;
});

describe("daily curve", () => {
  test("has one table row per day, with formatted values", () => {
    mount(<DailyChart daily={DAILY} language="en" />);

    expect(bodyRows()).toEqual([
      ["1 Nov 2026", "2,000"],
      ["2 Nov 2026", "3,000"],
    ]);
  });

  test("has an accessible name that gives the period", () => {
    mount(<DailyChart daily={DAILY} language="en" />);

    expect(
      screen.getByRole("img", { name: "Average audience per day, 1 Nov 2026 to 2 Nov 2026" }),
    ).toBeInTheDocument();
  });

  test("draws a visible point when there is a single day", () => {
    mount(<DailyChart daily={DAILY.slice(0, 1)} language="en" />);
    expect(lastDrawn().option.series[0]?.showSymbol).toBe(true);

    drawn.length = 0;
    mount(<DailyChart daily={DAILY} language="en" />);
    expect(lastDrawn().option.series[0]?.showSymbol).toBe(false);
  });
});

describe("channel ranking", () => {
  test("keeps the order of the API and marks the selection in words", () => {
    mount(<ChannelRanking ranking={RANKING} selected="alpha" language="en" />);

    expect(bodyRows()).toEqual([
      ["Delta", "3,000", "31.2%"],
      ["Alpha (selected)", "1,500", "—"],
    ]);
    expect(lastDrawn().option.yAxis.data).toEqual(["Delta", "Alpha (selected)"]);
    expect(screen.getByRole("img", { name: "Average audience by channel" })).toBeInTheDocument();
  });

  test("marks nothing when no channel is selected", () => {
    mount(<ChannelRanking ranking={RANKING} selected={null} language="fr" />, "fr");

    expect(bodyRows().map((row) => row[0])).toEqual(["Delta", "Alpha"]);
  });
});

test("both charts keep their tooltip inside their box, so clipping never cuts one", () => {
  mount(<DailyChart daily={DAILY} language="en" />);
  expect(lastDrawn().option.tooltip.confine).toBe(true);

  mount(<ChannelRanking ranking={RANKING} selected={null} language="en" />);
  expect(lastDrawn().option.tooltip.confine).toBe(true);
});

describe("on the overview", () => {
  test("shows both charts under the indicators", async () => {
    fakeApi("admin@boreal.example");
    server.use(
      http.get("*/api/v1/overview", () =>
        HttpResponse.json({ ...overviewOf({}), daily: DAILY, ranking: RANKING }),
      ),
    );
    renderApp("/");

    expect(await screen.findByTestId("kpis")).toBeInTheDocument();
    expect(screen.getAllByRole("img")).toHaveLength(2);
    expect(screen.getAllByText("View data")).toHaveLength(2);
  });
});
