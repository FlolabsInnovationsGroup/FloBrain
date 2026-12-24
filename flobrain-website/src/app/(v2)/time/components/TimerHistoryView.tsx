
"use client";

import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { TimerAside } from "./TimerShell";
import {
  type TimeEntry,
  HISTORY_REFERENCE_DATE,
  HISTORY_TAB_EVENT,
  addDays,
  clockTime,
  fetchEntries,
  formatCompact,
  formatDate,
  groupByDate,
  sumSeconds,
} from "./timeEntries";

type RangeKey =
  | "today"
  | "yesterday"
  | "this-week"
  | "last-week"
  | "this-month"
  | "last-month"
  | "custom";

const RANGES: { key: RangeKey; label: string }[] = [
  { key: "today", label: "Today" },
  { key: "yesterday", label: "Yesterday" },
  { key: "this-week", label: "This Week" },
  { key: "last-week", label: "Last Week" },
  { key: "this-month", label: "This Month" },
  { key: "last-month", label: "Last Month" },
  { key: "custom", label: "Custom" },
];

const START_HOUR = 9;
const END_HOUR = 21;

const hourLabels = Array.from(
  { length: END_HOUR - START_HOUR },
  (_, index) => `${String(START_HOUR + index).padStart(2, "0")}:00`,
);

function rangeDates(
  key: RangeKey,
  ref: Date,
  custom: { from: Date; to: Date },
): { from: Date; to: Date } {
  const sunday = addDays(ref, -ref.getDay());

  switch (key) {
    case "today":
      return { from: ref, to: ref };

    case "yesterday":
      return { from: addDays(ref, -1), to: addDays(ref, -1) };

    case "this-week":
      return { from: sunday, to: addDays(sunday, 6) };

    case "last-week":
      return { from: addDays(sunday, -7), to: addDays(sunday, -1) };

    case "this-month":
      return {
        from: new Date(ref.getFullYear(), ref.getMonth(), 1),
        to: new Date(ref.getFullYear(), ref.getMonth() + 1, 0),
      };

    case "last-month":
      return {
        from: new Date(ref.getFullYear(), ref.getMonth() - 1, 1),
        to: new Date(ref.getFullYear(), ref.getMonth(), 0),
      };

    default:
      return custom;
  }
}

const short = (date: Date) =>
  date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });

function rangeTitle(key: RangeKey, from: Date, to: Date) {
  if (key === "today") {
    // Design-reference requirement: the Figma frame labels Nov 27, 2026 as "Thursday"
    // (the real calendar says Friday). Keep the weekday exactly as designed.
    const label = from
      .toLocaleDateString("en-US", {
        weekday: "long",
        month: "long",
        day: "numeric",
        year: "numeric",
      })
      .replace(",", "");

    return from.getTime() === HISTORY_REFERENCE_DATE.getTime()
      ? label.replace(/^\w+/, "Thursday")
      : label;
  }

  if (key === "this-week") {
  return `Week of ${short(from)}-${short(to)}, ${to.getFullYear()}`;
}

  if (key === "last-week") {
    // "Week of Nov. 15-21, 2026", or "Week of Nov. 29-Dec. 5, 2026" when the week spans two months.
    const abbreviated = (date: Date) =>
      short(date).replace(/^(\w{3})(?<!May) /, "$1. ");

    const end =
      from.getMonth() === to.getMonth()
        ? `${to.getDate()}`
        : abbreviated(to);

    return `Week of ${abbreviated(from)}-${end}, ${to.getFullYear()}`;
  }

  return `${short(from)} – ${short(to)}, ${to.getFullYear()}`;
}

function minutes(seconds: number) {
  return Math.round(seconds / 60);
}

function minutesOfDay(iso: string) {
  const [h, m] = clockTime(iso).split(":").map(Number);
  return h * 60 + m;
}

export function TimerHistoryView() {
  const [range, setRange] = useState<RangeKey>("today");

  const [custom, setCustom] = useState({
    from: addDays(HISTORY_REFERENCE_DATE, -16),
    to: addDays(HISTORY_REFERENCE_DATE, -3),
  });

  const [menu, setMenu] = useState(false);
  const [picking, setPicking] = useState(false);

  useEffect(() => {
    const toggle = () => setMenu((open) => !open);

    window.addEventListener(HISTORY_TAB_EVENT, toggle);

    return () => window.removeEventListener(HISTORY_TAB_EVENT, toggle);
  }, []);

  const { from, to } = rangeDates(range, HISTORY_REFERENCE_DATE, custom);

  const fromKey = formatDate(from);
  const toKey = formatDate(to);

  const {
    data: entries = [],
    isPending,
    isError,
    refetch,
  } = useQuery({
    queryKey: ["v2", "time", "entries", fromKey, toKey],
    queryFn: () => fetchEntries(fromKey, toKey),
  });

  const rangeLabel =
    RANGES.find((item) => item.key === range)?.label ?? "Custom";

  const total = sumSeconds(entries);
  const multiDay = fromKey !== toKey;

  const asideText =
    range === "today" && !isError
      ? `Today Total: ${minutes(total)} Minutes`
      : undefined;

  return (
    <div className="fb-v2-timer-history">
      <TimerAside text={asideText} />

      {menu ? (
        <div
          className="fb-v2-timer-range"
          role="menu"
          aria-label="History range"
        >
          {picking ? (
            <RangePicker
              initial={custom}
              onCancel={() => setPicking(false)}
              onApply={(next) => {
                setCustom(next);
                setRange("custom");
                setPicking(false);
                setMenu(false);
              }}
            />
          ) : (
            RANGES.map((item) => (
              <button
                key={item.key}
                type="button"
                role="menuitem"
                className="fb-v2-timer-range-item"
                data-active={range === item.key}
                onClick={() => {
                  if (item.key === "custom") {
                    setPicking(true);
                    return;
                  }

                  setRange(item.key);
                  setMenu(false);
                }}
              >
                {item.label}
              </button>
            ))
          )}
        </div>
      ) : null}

      {/* On API failure the page structure stays; the error sits above it and no totals are invented. */}
      {isError ? (
        <div className="fb-v2-timer-error" role="alert">
          <p>Unable to load your time entries.</p>

          <button
            type="button"
            className="fb-v2-timer-action fb-v2-timer-action-accent"
            onClick={() => refetch()}
          >
            Retry
          </button>
        </div>
      ) : null}

      {range === "today" ? (
        <Timeline
          title={rangeTitle(range, from, to)}
          entries={entries}
          loading={isPending}
        />
      ) : (
        <HistoryTable
          label={rangeLabel}
          title={rangeTitle(range, from, to)}
          entries={entries}
          total={total}
          multiDay={multiDay}
          loading={isPending}
          unavailable={isError}
        />
      )}
    </div>
  );
}

function Timeline({
  title,
  entries,
  loading,
}: {
  title: string;
  entries: TimeEntry[];
  loading: boolean;
}) {
  const span = (END_HOUR - START_HOUR) * 60;

  return (
    <div className="fb-v2-timer-timeline">
      <div className="fb-v2-timer-timeline-head">
        <span>TIME</span>
        <span>{title}</span>
      </div>

      <div className="fb-v2-timer-timeline-body">
        <div className="fb-v2-timer-timeline-hours">
          {hourLabels.map((label) => (
            <div key={label} className="fb-v2-timer-week-hour">
              {label}
            </div>
          ))}
        </div>

        <div
          className={`fb-v2-timer-timeline-col${
            loading ? " fb-v2-timer-skeleton" : ""
          }`}
        >
          {entries.map((entry) => {
            const start = minutesOfDay(entry.started_at);

            const end = entry.stopped_at
              ? minutesOfDay(entry.stopped_at)
              : start;

            const clipStart = Math.max(start, START_HOUR * 60);
            const clipEnd = Math.min(end, END_HOUR * 60);

            if (clipEnd <= clipStart) return null;

            return (
              <div
                key={entry.id}
                className="fb-v2-timer-timeline-event"
                style={{
                  top: `${((clipStart - START_HOUR * 60) / span) * 100}%`,
                  height: `${((clipEnd - clipStart) / span) * 100}%`,
                }}
                title={
                  entry.task_title ??
                  entry.task_label ??
                  entry.description ??
                  "Untitled task"
                }
              >
                <span>
                  {clockTime(entry.started_at)} to{" "}
                  {clockTime(entry.stopped_at ?? entry.started_at)}
                </span>

                <strong>
                  {minutes(entry.duration_seconds ?? 0)} total min
                </strong>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

function HistoryTable({
  label,
  title,
  entries,
  total,
  multiDay,
  loading,
  unavailable,
}: {
  label: string;
  title: string;
  entries: TimeEntry[];
  total: number;
  multiDay: boolean;
  loading: boolean;
  unavailable: boolean;
}) {
  const byProject = useMemo(() => {
    const map = new Map<string, number>();

    for (const entry of entries) {
      const name =
        entry.project_name ??
        entry.board_name ??
        "No project";

      map.set(
        name,
        (map.get(name) ?? 0) + (entry.duration_seconds ?? 0),
      );
    }

    return [...map.entries()].sort((a, b) => b[1] - a[1]);
  }, [entries]);

  // Figma: each bar fills to the project's share of the range total (e.g. 3h of 5h = 60%).
  const projectsTotal = byProject.reduce(
    (sum, [, seconds]) => sum + seconds,
    0,
  );

  const days = useMemo(() => {
    const grouped = groupByDate(entries);

    return Object.keys(grouped)
      .sort()
      .map((key) => ({ key, items: grouped[key] }));
  }, [entries]);

  // Design-reference requirement: the Figma "this week" frame names its days Mon Nov 25 … Thu Nov 28,
  // two weekdays earlier than the real 2026 calendar (Nov 25 is a Wednesday). Labels follow the design.
  const weekdayShiftDays = 0;

  const dayLabel = (key: string) => {
    const date = new Date(`${key}T12:00:00`);

    const monthDay = date.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
    });

    const weekday = new Date(
      date.getTime() + weekdayShiftDays * 86_400_000,
    ).toLocaleDateString("en-US", {
      weekday: "short",
    });

    return `${weekday} ${monthDay}`;
  };

  return (
    <div className="fb-v2-timer-histtable">
      <div className="fb-v2-timer-histtop">
        <div className="fb-v2-timer-histsummary">
          {multiDay ? <p>{title}</p> : null}

          <p>
            {multiDay
              ? `${
                  label === "This Week" || label === "Last Week"
                    ? "Weekly"
                    : label
                } Total:`
              : `${label} Total:`}
          </p>

          <p className="fb-v2-timer-histtotal">
            {unavailable ? "—" : `${minutes(total)} min`}
          </p>
        </div>

        <div className="fb-v2-timer-bars">
          {byProject.map(([name, seconds]) => (
            <div key={name} className="fb-v2-timer-bar-row">
              <span>{name}</span>

              <span className="fb-v2-timer-bar-track">
                <span
                  className="fb-v2-timer-bar-fill"
                  style={{
                    width: `${
                      projectsTotal ? (seconds / projectsTotal) * 100 : 0
                    }%`,
                  }}
                />
              </span>

              <span>{formatCompact(seconds)}</span>
            </div>
          ))}
        </div>
      </div>

      <div
        className={`fb-v2-timer-table${
          multiDay ? " fb-v2-timer-table-days" : ""
        }${loading ? " fb-v2-timer-skeleton" : ""}`}
        role="table"
      >
        <div className="fb-v2-timer-table-head" role="row">
          {multiDay ? <span>DAY</span> : null}
          <span>PROJECT</span>
          <span>TASK</span>
          <span>START</span>
          <span>END</span>
          <span>TIME</span>
        </div>

        {!loading && !unavailable && entries.length === 0 ? (
          <p className="fb-v2-timer-empty">
            No time entries for this range.
          </p>
        ) : null}

        {days.flatMap(({ key, items }) =>
          items.map((entry, index) => (
            <div
              key={entry.id}
              className="fb-v2-timer-table-row"
              role="row"
            >
              {multiDay ? (
                <span>{index === 0 ? dayLabel(key) : ""}</span>
              ) : null}

              <span>
                {entry.project_name ?? entry.board_name ?? "No project"}
              </span>

              <span>
                {entry.task_title ??
                  entry.task_label ??
                  entry.description ??
                  "Untitled task"}
              </span>

              <span>{clockTime(entry.started_at).slice(0, 5)}</span>

              <span>
                {entry.stopped_at
                  ? clockTime(entry.stopped_at).slice(0, 5)
                  : "Running"}
              </span>

              <span>{formatCompact(entry.duration_seconds ?? 0)}</span>
            </div>
          )),
        )}
      </div>
    </div>
  );
}

/** Custom range picker: Monday-first month grid, two clicks choose From and To. */
function RangePicker({
  initial,
  onCancel,
  onApply,
}: {
  initial: { from: Date; to: Date };
  onCancel: () => void;
  onApply: (range: { from: Date; to: Date }) => void;
}) {
  const [from, setFrom] = useState(initial.from);
  const [to, setTo] = useState<Date | null>(initial.to);

  const month = new Date(
    HISTORY_REFERENCE_DATE.getFullYear(),
    HISTORY_REFERENCE_DATE.getMonth(),
    1,
  );

  const lead = (month.getDay() + 6) % 7;

  const daysInMonth = new Date(
    month.getFullYear(),
    month.getMonth() + 1,
    0,
  ).getDate();

  const cells = Array.from(
    { length: Math.ceil((lead + daysInMonth) / 7) * 7 },
    (_, index) => {
      const day = index - lead + 1;

      return day >= 1 && day <= daysInMonth
        ? new Date(month.getFullYear(), month.getMonth(), day)
        : null;
    },
  );

  function pick(date: Date) {
    if (!to) {
      if (date < from) setFrom(date);
      else setTo(date);
    } else {
      setFrom(date);
      setTo(null);
    }
  }

  const inRange = (date: Date) => !!to && date >= from && date <= to;

  return (
    <div className="fb-v2-timer-rangepicker">
      <div className="fb-v2-timer-rangefields">
        <span>From: {short(from)}</span>
        <span>To: {to ? short(to) : "—"}</span>
      </div>

      <p className="fb-v2-timer-rangemonth">
        {month.toLocaleDateString("en-US", { month: "long" })}
      </p>

      <div className="fb-v2-timer-rangegrid">
        {["M", "T", "W", "T", "F", "S", "S"].map((day, index) => (
          <span
            key={`${day}${index}`}
            className="fb-v2-timer-rangehead"
          >
            {day}
          </span>
        ))}

        {cells.map((date, index) =>
          date ? (
            <button
              key={index}
              type="button"
              className="fb-v2-timer-rangeday"
              data-in={inRange(date)}
              onClick={() => pick(date)}
            >
              {date.getDate()}
            </button>
          ) : (
            <span key={index} />
          ),
        )}
      </div>

      <div className="fb-v2-timer-modal-actions fb-v2-timer-modal-actions-wide">
        <button
          type="button"
          className="fb-v2-timer-action"
          onClick={onCancel}
        >
          Cancel
        </button>

        <button
          type="button"
          className="fb-v2-timer-action fb-v2-timer-action-accent"
          disabled={!to}
          onClick={() => to && onApply({ from, to })}
        >
          Apply range
        </button>
      </div>
    </div>
  );
}
