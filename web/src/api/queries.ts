/** The data the screens read. */
import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "./client";
import type { Meta } from "./types";

/** The channels and dates the signed-in organisation can look at. */
export function useMeta() {
  return useQuery({
    queryKey: ["meta"],
    queryFn: ({ signal }) => apiFetch<Meta>("/api/v1/meta", { signal }),
  });
}
