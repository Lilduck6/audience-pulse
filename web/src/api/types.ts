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
