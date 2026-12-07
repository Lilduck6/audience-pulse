/** The filters of a view, as written in its URL. */

export type Filters = { from: string | null; to: string | null; channel: string | null };

/** Return the date when it is a real calendar day written YYYY-MM-DD. */
function validDay(raw: string | null): string | null {
  if (!raw || !/^\d{4}-\d{2}-\d{2}$/.test(raw) || raw.startsWith("0000")) return null;
  const day = new Date(`${raw}T00:00:00Z`);
  // 30 February would silently become 2 March: it must read back unchanged.
  return !Number.isNaN(day.getTime()) && day.toISOString().startsWith(raw) ? raw : null;
}

/** Read the filters of a URL, replacing anything invalid by the default. */
export function parseFilters(params: URLSearchParams, channelIds: readonly string[]): Filters {
  let from = validDay(params.get("from"));
  let to = validDay(params.get("to"));
  if (from && to && from > to) [from, to] = [null, null];
  const channel = params.get("channel");
  return { from, to, channel: channel && channelIds.includes(channel) ? channel : null };
}

/** Write the filters that are set. */
export function toSearchParams(filters: Filters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.from) params.set("from", filters.from);
  if (filters.to) params.set("to", filters.to);
  if (filters.channel) params.set("channel", filters.channel);
  return params;
}
