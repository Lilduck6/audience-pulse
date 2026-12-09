/** The only place that talks HTTP. */

let csrfToken: string | null = null;

/** Remember the session's token: required to change something, and sent with every request. */
export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

/** A request that did not succeed. `status` is 0 when no answer arrived. */
export class ApiError extends Error {
  /** Keep the HTTP status and the API's error word. */
  constructor(
    readonly status: number,
    readonly detail: string,
  ) {
    super(`${String(status)} ${detail}`);
    this.name = "ApiError";
  }
}

/** Read the API's error word, if the body carries one. */
function detailOf(body: unknown): string {
  if (typeof body === "object" && body !== null && "detail" in body) {
    const { detail } = body;
    if (typeof detail === "string") return detail;
  }
  return "request_failed";
}

/** Call the API and return its JSON, or throw an ApiError. */
export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  // Also on a reading: the API refuses it if the browser now holds another session.
  if (csrfToken) headers.set("X-CSRF-Token", csrfToken);
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(new URL(path, window.location.origin), {
      ...init,
      method,
      headers,
      credentials: "same-origin",
    });
  } catch (error) {
    // A cancelled request is not a network failure.
    if (init.signal?.aborted) throw error;
    throw new ApiError(0, "network_error");
  }
  if (response.status === 204) return undefined as T;

  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new ApiError(response.status, "invalid_response");
  }
  if (!response.ok) throw new ApiError(response.status, detailOf(body));
  return body as T;
}
