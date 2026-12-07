/** The data the screens read. */
import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { type Filters, toSearchParams } from "../filters/filters";
import { apiFetch } from "./client";
import type { Meta, Overview } from "./types";

/** The channels and dates the signed-in organisation can look at. */
export function useMeta() {
  return useQuery({
    queryKey: ["meta"],
    queryFn: ({ signal }) => apiFetch<Meta>("/api/v1/meta", { signal }),
  });
}

/**
 * The figures of a view. Wait until `enabled`, so that only a channel checked against the list is
 * ever sent. Each filter combination is cached apart: a late answer cannot replace a newer one.
 */
export function useOverview(filters: Filters, enabled: boolean) {
  return useQuery({
    queryKey: ["overview", filters],
    queryFn: ({ signal }) =>
      apiFetch<Overview>(`/api/v1/overview?${toSearchParams(filters).toString()}`, { signal }),
    placeholderData: keepPreviousData,
    enabled,
  });
}
