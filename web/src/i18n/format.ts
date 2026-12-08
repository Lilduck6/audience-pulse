/** Numbers and dates, written the way each language writes them. */

/** English follows British habits: day before month. */
const locale = (language: string) => (language === "fr" ? "fr-FR" : "en-GB");

/** A calendar day (YYYY-MM-DD). Read and written in UTC, so it never slips to another day. */
export function formatDay(iso: string, language: string): string {
  return new Intl.DateTimeFormat(locale(language), {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${iso}T00:00:00Z`));
}

/** An instant, in the reader's own time zone. */
export function formatDateTime(iso: string, language: string): string {
  return new Intl.DateTimeFormat(locale(language), {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

/** A whole number with grouped thousands. */
export function formatInt(value: number, language: string): string {
  return new Intl.NumberFormat(locale(language), { maximumFractionDigits: 0 }).format(value);
}

/** A ratio between 0 and 1 as a percentage. */
export function formatPercent(ratio: number, language: string): string {
  return new Intl.NumberFormat(locale(language), {
    style: "percent",
    maximumFractionDigits: 1,
  }).format(ratio);
}

/** A large number shortened for a chart axis or a bar label. */
export function formatCompact(value: number, language: string): string {
  // British English writes millions "m", which reads as metres on an axis.
  return new Intl.NumberFormat(language === "fr" ? "fr-FR" : "en-US", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
}

/** A chart tick: the day, or the month and year when the period spans several years. */
export function formatTick(iso: string, language: string, withYear: boolean): string {
  return new Intl.DateTimeFormat(locale(language), {
    ...(withYear ? { month: "short", year: "numeric" } : { day: "numeric", month: "short" }),
    timeZone: "UTC",
  }).format(new Date(`${iso}T00:00:00Z`));
}
