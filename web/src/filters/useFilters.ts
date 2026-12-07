/** Read and change the filters held by the address bar. */
import { useEffect } from "react";
import { useSearchParams } from "react-router";

import { type Filters, parseFilters, toSearchParams } from "./filters";

/** Discard a foreign channel only after the organisation's channels are known. */
export function useFilters(
  channelIds: readonly string[],
  channelsLoaded = channelIds.length > 0,
): [Filters, (patch: Partial<Filters>) => void] {
  const [params, setParams] = useSearchParams();
  const channel = params.get("channel");
  const invalidChannel = channelsLoaded && channel !== null && !channelIds.includes(channel);
  useEffect(() => {
    if (invalidChannel) {
      const next = new URLSearchParams(params);
      next.delete("channel");
      setParams(next, { replace: true });
    }
  }, [invalidChannel, params, setParams]);

  const update = (patch: Partial<Filters>) => {
    setParams((current) => {
      const known = channelsLoaded ? channelIds : current.getAll("channel").slice(0, 1);
      return toSearchParams({ ...parseFilters(current, known), ...patch });
    });
  };

  return [parseFilters(params, channelIds), update];
}
