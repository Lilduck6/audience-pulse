/** Alerts, rules and their history, and the changes an administrator can make. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { sessionChanged } from "../auth/session";
import { ApiError, apiFetch } from "./client";
import type { Alert, JournalEntry, Rule } from "./types";

const RULES_URL = "/api/v1/alert-rules";
const RULES_KEY = ["alert-rules"];
const JOURNAL_KEY = ["alert-journal"];

/** The organisation's latest alerts. */
export function useAlerts() {
  return useQuery({
    queryKey: ["alerts"],
    queryFn: ({ signal }) => apiFetch<Alert[]>("/api/v1/alerts", { signal }),
  });
}

/** The organisation's rules. Only an administrator may ask. */
export function useRules() {
  return useQuery({
    queryKey: RULES_KEY,
    queryFn: ({ signal }) => apiFetch<Rule[]>(RULES_URL, { signal }),
  });
}

/** The latest changes of rules. Only an administrator may ask. */
export function useJournal() {
  return useQuery({
    queryKey: JOURNAL_KEY,
    queryFn: ({ signal }) => apiFetch<JournalEntry[]>("/api/v1/alert-journal", { signal }),
  });
}

/** A change of rules. Whatever the answer, the rules and their history are read again. */
function useRuleChange<Input, Output>(send: (input: Input) => Promise<Output>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: send,
    onError: async (error) => {
      // A refused token or role means the session changed in another tab.
      if (error instanceof ApiError && error.status === 403) await sessionChanged(client);
    },
    onSettled: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: RULES_KEY }),
        client.invalidateQueries({ queryKey: JOURNAL_KEY }),
      ]),
  });
}

/** Create an active rule. */
export function useCreateRule() {
  return useRuleChange((rule: { channel: string; drop_percent: number }) =>
    apiFetch<Rule>(RULES_URL, { method: "POST", body: JSON.stringify(rule) }),
  );
}

/** Activate or deactivate a rule. */
export function useSetRuleActive() {
  return useRuleChange(({ id, active }: { id: string; active: boolean }) =>
    apiFetch<Rule>(`${RULES_URL}/${id}`, { method: "PATCH", body: JSON.stringify({ active }) }),
  );
}

/** Delete a rule. */
export function useDeleteRule() {
  return useRuleChange((id: string) =>
    apiFetch<undefined>(`${RULES_URL}/${id}`, { method: "DELETE" }),
  );
}
