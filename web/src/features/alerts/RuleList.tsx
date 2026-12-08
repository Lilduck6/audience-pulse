/** The organisation's rules, each with what can be done to it. */
import { useTranslation } from "react-i18next";

import { useDeleteRule, useRules, useSetRuleActive } from "../../api/alerts";
import type { Rule } from "../../api/types";
import { DataState } from "../overview/DataState";
import { changeMessage } from "./changeMessage";

/** Activate, deactivate or delete; deleting asks first. */
export function RuleList() {
  const { t } = useTranslation();
  const rules = useRules();
  const setActive = useSetRuleActive();
  const remove = useDeleteRule();
  const busy = setActive.isPending || remove.isPending;
  const refusal = changeMessage(setActive.error ?? remove.error);

  const toggle = (rule: Rule) => {
    remove.reset();
    setActive.mutate({ id: rule.id, active: !rule.active });
  };
  const destroy = (rule: Rule) => {
    if (!window.confirm(t("alerts.confirm"))) return;
    setActive.reset();
    remove.mutate(rule.id);
  };

  if (rules.isError)
    return (
      <DataState
        status="error"
        message={t("alerts.rulesError")}
        onRetry={() => void rules.refetch()}
      />
    );
  if (!rules.data) return <DataState status="loading" />;

  return (
    <>
      {rules.data.length === 0 && <p className="quiet">{t("alerts.noRules")}</p>}
      <ul className="rules">
        {rules.data.map((rule) => {
          const named = { channel: rule.channel_name, percent: rule.drop_percent };
          return (
            <li key={rule.id}>
              <span className="rule">{t("alerts.summary", named)}</span>
              <span className="quiet">{t(rule.active ? "alerts.active" : "alerts.inactive")}</span>
              <button
                type="button"
                disabled={busy}
                aria-label={t(
                  rule.active ? "alerts.deactivateNamed" : "alerts.activateNamed",
                  named,
                )}
                onClick={() => {
                  toggle(rule);
                }}
              >
                {t(rule.active ? "alerts.deactivate" : "alerts.activate")}
              </button>
              <button
                type="button"
                disabled={busy}
                aria-label={t("alerts.deleteNamed", named)}
                onClick={() => {
                  destroy(rule);
                }}
              >
                {t("alerts.delete")}
              </button>
            </li>
          );
        })}
      </ul>
      {refusal && (
        <p role="alert" className="error">
          {t(refusal)}
        </p>
      )}
    </>
  );
}
