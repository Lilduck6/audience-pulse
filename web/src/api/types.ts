/** The shapes the API answers with. */

export type Session = {
  email: string;
  role: "admin" | "analyst";
  organisation: { id: string; name: string };
  csrf_token: string;
};

export type Meta = {
  channels: { id: string; name: string }[];
  first_date: string | null;
  last_date: string | null;
  last_loaded_at: string | null;
};

export type Kpis = {
  average_audience: number;
  market_share: number | null;
  hours_viewed: number;
  live_hours: number;
  replay_hours: number;
};

export type DailyPoint = { date: string; average_audience: number };

export type RankingEntry = {
  channel_id: string;
  name: string;
  average_audience: number;
  market_share: number | null;
};

/** `from` and `to` are null only while no data is loaded. */
export type Overview = {
  from: string | null;
  to: string | null;
  channel: string | null;
  kpis: Kpis | null;
  daily: DailyPoint[];
  ranking: RankingEntry[];
};
