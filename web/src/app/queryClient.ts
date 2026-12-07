/** The cache of server data, and what a lost session does to it. */
import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";

import { ApiError } from "../api/client";
import { forgetSession } from "../auth/session";

/** Create the cache. Any request refused for lack of a session empties it. */
export function createQueryClient(): QueryClient {
  const onError = (error: Error) => {
    // A wrong password is also a 401, but no session was lost.
    if (error instanceof ApiError && error.status === 401 && error.detail !== "invalid_credentials")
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
