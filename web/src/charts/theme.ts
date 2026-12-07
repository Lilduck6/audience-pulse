/** Chart colours and text, matching the tokens of styles/tokens.css (the library needs values). */

export const SERIES = "#2743c4";
export const MUTED = "#aab3c5";
export const GRID = "#e3e7ee";
export const INK = "#182238";
export const QUIET = "#545f75";

export const TEXT = { fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif' };
export const AXIS_LABEL = { color: QUIET, fontSize: 12 };
// Kept inside the chart's box, which is clipped.
export const TOOLTIP = { confine: true };
