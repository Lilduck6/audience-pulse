/** The form that creates a rule. */
import { type SyntheticEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { useCreateRule } from "../../api/alerts";
import { useMeta } from "../../api/queries";
import { DataState } from "../overview/DataState";
import { changeMessage } from "./changeMessage";

/** A channel and a threshold from 1 to 90. The server checks both again. */
export function RuleForm() {
  const { t } = useTranslation();
  const meta = useMeta();
  const create = useCreateRule();
  const [chosen, setChosen] = useState("");
  const [percent, setPercent] = useState("25");
  const channel = chosen || (meta.data?.channels[0]?.id ?? "");
  const refusal = changeMessage(create.error);

  const send = (event: SyntheticEvent) => {
    event.preventDefault();
    create.mutate({ channel, drop_percent: Number(percent) });
  };

  if (meta.isError) return <DataState status="error" onRetry={() => void meta.refetch()} />;
  return (
    <>
      <form className="filters" onSubmit={send}>
        <label>
          {t("alerts.channel")}
          <select
            value={channel}
            onChange={(event) => {
              setChosen(event.target.value);
            }}
          >
            {meta.data?.channels.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("alerts.ruleDrop")}
          <input
            type="number"
            min={1}
            max={90}
            step={1}
            required
            value={percent}
            onChange={(event) => {
              setPercent(event.target.value);
            }}
          />
        </label>
        {/* Disabled while sending, so that a double click creates one rule. */}
        <button type="submit" className="primary" disabled={!channel || create.isPending}>
          {t("alerts.create")}
        </button>
      </form>
      {refusal && (
        <p role="alert" className="error">
          {t(refusal)}
        </p>
      )}
    </>
  );
}
