/** Period and channel, in one row above the figures. */
import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { Meta } from "../../api/types";
import type { Filters } from "../../filters/filters";

type Props = {
  meta: Meta;
  filters: Filters;
  /** The period actually on screen, which the API chose when the URL names none. */
  shown: { from: string | null; to: string | null };
  onChange: (patch: Partial<Filters>) => void;
};

type DateFieldProps = {
  label: string;
  value: string;
  min: string | null;
  max: string | null;
  onCommit: (value: string | null) => void;
};

/** A date input that applies its value only once it is a plausible date. */
function DateField({ label, value, min, max, onCommit }: DateFieldProps) {
  const [draft, setDraft] = useState(value);
  const [applied, setApplied] = useState(value);
  if (value !== applied) {
    // The view changed from outside (back button, reset): follow it.
    setApplied(value);
    setDraft(value);
  }
  return (
    <label>
      {label}
      <input
        type="date"
        value={draft}
        min={min ?? undefined}
        max={max ?? undefined}
        onChange={(event) => {
          const next = event.target.value;
          setDraft(next);
          // While the year is being typed the field reports 0002, 0020, 0202.
          if (next === "" || next >= "1000") onCommit(next || null);
        }}
      />
    </label>
  );
}

/** Choose a period and a channel; every choice goes to the URL. */
export function FiltersBar({ meta, filters, shown, onChange }: Props) {
  const { t } = useTranslation();
  const from = filters.from ?? shown.from;
  const to = filters.to ?? shown.to;
  return (
    <form
      className="filters"
      aria-label={t("overview.filters")}
      onSubmit={(event) => {
        event.preventDefault();
      }}
    >
      <DateField
        label={t("overview.from")}
        value={from ?? ""}
        min={meta.first_date}
        max={meta.last_date}
        onCommit={(next) => {
          // Keep the other date on screen, unless the period would run backwards.
          onChange({ from: next, to: next && to && next > to ? null : to });
        }}
      />
      <DateField
        label={t("overview.to")}
        value={to ?? ""}
        min={meta.first_date}
        max={meta.last_date}
        onCommit={(next) => {
          onChange({ to: next, from: next && from && from > next ? null : from });
        }}
      />
      <label>
        {t("overview.channel")}
        <select
          value={filters.channel ?? ""}
          onChange={(event) => {
            onChange({ channel: event.target.value || null });
          }}
        >
          <option value="">{t("overview.allChannels")}</option>
          {meta.channels.map((channel) => (
            <option key={channel.id} value={channel.id}>
              {channel.name}
            </option>
          ))}
        </select>
      </label>
      <button
        type="button"
        onClick={() => {
          onChange({ from: null, to: null, channel: null });
        }}
      >
        {t("overview.reset")}
      </button>
    </form>
  );
}
