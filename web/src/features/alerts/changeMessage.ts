/** Which words explain a refused change of rule. */
import { ApiError } from "../../api/client";

/** Return the translation key, or null when the list refreshing says it all. */
export function changeMessage(error: Error | null): string | null {
  if (!error) return null;
  if (error instanceof ApiError) {
    // Already deleted elsewhere: the rule simply leaves the list.
    if (error.detail === "unknown_rule") return null;
    if (error.detail === "duplicate_rule") return "alerts.duplicate";
    if (error.detail === "alerts_unavailable") return "alerts.unavailable";
    if (error.detail === "alerts_busy") return "alerts.busy";
  }
  return "alerts.failed";
}
