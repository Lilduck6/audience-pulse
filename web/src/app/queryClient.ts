/** The cache of server data, and what a lost session does to it. */
import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";

import { ApiError } from "../api/client";
import { forgetSession, sessionReplaced } from "../auth/session";

/** Create the cache. A request refused because the session ended or changed empties it. */
export function createQueryClient(): QueryClient {
  const onError = (error: Error) => {
    if (!(error instanceof ApiError)) return;
    // Another tab signed in: ask who we are now, and read everything again.
    if (error.detail === "session_changed") void sessionReplaced(client);
    // A wrong password is also a 401, but no session was lost.
    else if (error.status === 401 && error.detail !== "invalid_credentials")
      forgetSession(client, false);
  };
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    // Failures are shown with a button to retry, rather than retried silently.
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
  });
  return client;
}
