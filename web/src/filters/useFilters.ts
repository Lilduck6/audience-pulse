/** Read and change the filters held by the address bar. */
import { useSearchParams } from "react-router";

import { type Filters, parseFilters, toSearchParams } from "./filters";

/** The current filters and a way to change some of them. `channelIds` is empty until known. */
export function useFilters(
  channelIds: readonly string[],
): [Filters, (patch: Partial<Filters>) => void] {
  const [params, setParams] = useSearchParams();

  const update = (patch: Partial<Filters>) => {
    setParams((current) => {
      // Without the list we cannot judge the channel, so we must not erase it.
      const known = channelIds.length > 0 ? channelIds : current.getAll("channel").slice(0, 1);
      return toSearchParams({ ...parseFilters(current, known), ...patch });
    });
  };

  return [parseFilters(params, channelIds), update];
}
