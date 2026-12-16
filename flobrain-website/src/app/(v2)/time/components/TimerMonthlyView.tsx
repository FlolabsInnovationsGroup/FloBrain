"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  clockTime,
  fetchEntries,
  formatDate,
  formatHoursMinutes,
  groupByDate,
  TIMER_REFERENCE_DATE,
  sumSeconds,
} from "./timeEntries";

type Cell = { date: Date; inMonth: boolean };

const weekdays = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];

// "2h10m16s" (selected-date total)
function formatHms(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const secs = seconds % 60;
  return `${hours}h${minutes}m${secs}s`;
}

export function TimerMonthlyView() {
  const [today] = useState(() => TIMER_REFERENCE_DATE);

  // Figma shows no month navigation; the month is fixed to the reference month (Oct 2026).
  const year = today.getFullYear();
  const month = today.getMonth();
  const [selectedDate, setSelectedDate] = useState(formatDate(today));

  const firstDate = formatDate(new Date(year, month, 1));
  const lastDate = formatDate(new Date(year, month + 1, 0));

  const {
    data: entries = [],
    isPending,
    isError,
    refetch,
  } = useQuery({
    queryKey: ["v2", "time", "entries", firstDate, lastDate],
    queryFn: () => fetchEntries(firstDate, lastDate),
  });

  // Whole weeks, Sunday first; days outside the month are shown dimmed.
  const cells = useMemo<Cell[]>(() => {
    const lead = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const total = Math.ceil((lead + daysInMonth) / 7) * 7;
    return Array.from({ length: total }, (_, index) => {
      const date = new Date(year, month, index - lead + 1);
      return { date, inMonth: date.getMonth() === month };
    });
  }, [year, month]);

  const entriesByDate = useMemo(() => groupByDate(entries), [entries]);

  const selectedEntries = entriesByDate[selectedDate] ?? [];
  const selectedLabel = new Date(`${selectedDate}T12:00:00`).toLocaleDateString(
    "en-US",
    { weekday: "long", month: "short", day: "numeric" },
  );

  return (
    <>
      <section className="fb-v2-timer-card fb-v2-timer-month" aria-label="Monthly calendar">
        <div className="fb-v2-timer-card-head">
          <span>Monthly Calendar</span>
          <span>
            {new Date(year, month, 1).toLocaleDateString("en-US", {
              month: "short",
              year: "numeric",
            })}
          </span>
        </div>

        <div className="fb-v2-timer-grid fb-v2-timer-weekdays">
          {weekdays.map((day) => (
            <div key={day}>{day}</div>
          ))}
        </div>

        {/* Dates always render; only the per-day totals depend on the API. */}
        <div className="fb-v2-timer-grid">
          {cells.map(({ date, inMonth }) => {
            const key = formatDate(date);
            const seconds = inMonth
              ? sumSeconds(entriesByDate[key] ?? [])
              : 0;

            return (
              <button
                key={key}
                type="button"
                className="fb-v2-timer-cell"
                data-muted={!inMonth}
                data-loading={isPending && inMonth}
                disabled={!inMonth}
                aria-pressed={inMonth && key === selectedDate}
                onClick={() => setSelectedDate(key)}
              >
                <span>{date.getDate()}</span>
                {seconds > 0 && (
                  <span className="fb-v2-timer-cell-total">
                    {formatHoursMinutes(seconds)}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <div className="fb-v2-timer-selected">
          <span>Selected Date: {selectedLabel}</span>
          <span>Total: {formatHms(sumSeconds(selectedEntries))}</span>
        </div>

        <div className="fb-v2-timer-entries">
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
          ) : selectedEntries.length === 0 && !isPending ? (
            <p className="fb-v2-timer-empty">No time entries for this day.</p>
          ) : (
            selectedEntries.map((entry) => (
              <div key={entry.id} className="fb-v2-timer-entry">
                <span>
                  {clockTime(entry.started_at)} –{" "}
                  {entry.stopped_at ? clockTime(entry.stopped_at) : "Running"}
                </span>
                <span>{entry.task_title}</span>
              </div>
            ))
          )}
        </div>
      </section>
    </>
  );
}
