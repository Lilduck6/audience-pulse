/** Who is signed in, and what happens to cached data when that changes. */
import { type Query, type QueryClient, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, apiFetch, setCsrfToken } from "../api/client";
import type { Session } from "../api/types";

const SESSION_KEY = ["session"];
const LEFT_KEY = ["left-by-choice"];

/** Everything cached that belongs to a user, as opposed to the session itself. */
const isUserData = (query: Query) =>
  query.queryKey[0] !== SESSION_KEY[0] && query.queryKey[0] !== LEFT_KEY[0];

/** Forget the previous user's data, including answers still on their way. */
function dropUserData(client: QueryClient): void {
  void client.cancelQueries({ predicate: isUserData });
  client.removeQueries({ predicate: isUserData });
}

/** The session changed in another tab: forget what was cached and ask who we are again. */
export async function sessionChanged(client: QueryClient): Promise<void> {
  dropUserData(client);
  await client.invalidateQueries({ queryKey: SESSION_KEY });
}

/**
 * A reading was refused because the browser holds another session. Who we are becomes unknown, so
 * the pages leave the screen and read nothing until the new session is known: reading earlier
 * would only be refused again, over and over.
 */
export async function sessionReplaced(client: QueryClient): Promise<void> {
  void client.cancelQueries({ predicate: isUserData });
  // The order matters: data removed while its page is still on screen would be asked for again.
  await client.resetQueries({ queryKey: SESSION_KEY });
  dropUserData(client);
}

/** Record that nobody is signed in any more, by choice or because the session ended. */
export function forgetSession(client: QueryClient, byChoice: boolean): void {
  client.setQueryData(LEFT_KEY, byChoice);
  setCsrfToken(null);
  client.setQueryData(SESSION_KEY, null);
  dropUserData(client);
}

/** Tell whether the user signed out, so that their view is not offered to the next person. */
export function leftByChoice(client: QueryClient): boolean {
  return client.getQueryData(LEFT_KEY) === true;
}

/** Ask the server who we are; null means nobody. */
async function fetchSession(): Promise<Session | null> {
  try {
    const session = await apiFetch<Session>("/api/v1/auth/me");
    setCsrfToken(session.csrf_token);
    return session;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      setCsrfToken(null);
      return null;
    }
    throw error;
  }
}

/** The signed-in user: undefined while unknown, null when nobody is. */
export function useSession() {
  return useQuery({
    queryKey: SESSION_KEY,
    queryFn: fetchSession,
    staleTime: Infinity,
    gcTime: Infinity,
  });
}

/** Open a session. */
export function useLogin() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (credentials: { email: string; password: string }) =>
      apiFetch<Session>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify(credentials),
      }),
    // The password is not kept in the cache once the form is gone.
    gcTime: 0,
    onMutate: () => client.cancelQueries({ queryKey: SESSION_KEY }),
    onSuccess: (session) => {
      dropUserData(client);
      client.setQueryData(LEFT_KEY, false);
      setCsrfToken(session.csrf_token);
      client.setQueryData(SESSION_KEY, session);
    },
  });
}

/** Close the session. It is only forgotten here once the server has confirmed. */
export function useLogout() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      try {
        await apiFetch<undefined>("/api/v1/auth/logout", { method: "POST" });
      } catch (error) {
        // Already signed out is what was asked.
        if (!(error instanceof ApiError && error.status === 401)) throw error;
      }
    },
    onSuccess: () => {
      forgetSession(client, true);
    },
    onError: async (error) => {
      // A refused token means the session changed in another tab: read it again.
      if (error instanceof ApiError && error.status === 403) await sessionChanged(client);
    },
  });
}
