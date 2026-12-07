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
