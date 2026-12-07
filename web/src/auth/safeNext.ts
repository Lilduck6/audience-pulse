/** Decide where to go after signing in. */

// Only used to resolve the address; nothing is ever requested from it.
const BASE = "http://internal.invalid";

/** Return `raw` when it is a page of this application, and the home page otherwise. */
export function safeNext(raw: string | null): string {
  if (!raw?.startsWith("/")) return "/";
  // The parser reads "//host" and "/\host" as another site, as a browser would.
  const url = new URL(raw, BASE);
  const leaves = url.origin !== BASE || url.pathname.startsWith("//");
  if (leaves || url.pathname === "/login") return "/";
  return url.pathname + url.search + url.hash;
}
