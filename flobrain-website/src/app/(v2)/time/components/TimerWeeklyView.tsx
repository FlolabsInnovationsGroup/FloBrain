"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { TimerAside } from "./TimerShell";
import {
  type TimeEntry,
  clockTime,
  fetchEntries,
  formatDate,
  formatHoursMinutes,
  groupByDate,
  sumSeconds,
  TIMER_REFERENCE_DATE,
} from "./timeEntries";

const weekdays = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];

// Visible grid per the Figma: 08:00 row through the 17:00 row (ends 18:00).
const START_HOUR = 8;
const END_HOUR = 18;
const hourLabels = Array.from(
  { length: END_HOUR - START_HOUR },
  (_, index) => `${String(START_HOUR + index).padStart(2, "0")}:00`,
);

function minutesOfDay(iso: string) {
  const [hours, minutes] = clockTime(iso).split(":").map(Number);
  return hours * 60 + minutes;
}

function placement(entry: TimeEntry) {
  const start = minutesOfDay(entry.started_at);
  const sameDay =
    entry.stopped_at && entry.stopped_at.slice(0, 10) === entry.started_at.slice(0, 10);
  const end = entry.stopped_at
    ? sameDay
      ? minutesOfDay(entry.stopped_at)
      : 24 * 60
    : Math.max(start, minutesOfDay(new Date().toISOString()));

  const from = Math.max(start, START_HOUR * 60);
  const to = Math.min(end, END_HOUR * 60);
  if (to <= from) return null;

  const span = (END_HOUR - START_HOUR) * 60;
  return {
    top: ((from - START_HOUR * 60) / span) * 100,
    height: ((to - from) / span) * 100,
    minutes: end - start,
  };
}

export function TimerWeeklyView() {
  const [today] = useState(() => TIMER_REFERENCE_DATE);
  const todayKey = formatDate(today);

  // Sunday-first week containing the reference date: Oct 25–31, 2026 (no week navigation in Figma).
  const days = useMemo(() => {
    const sunday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - today.getDay());
    return Array.from(
      { length: 7 },
      (_, index) => new Date(sunday.getFullYear(), sunday.getMonth(), sunday.getDate() + index),
    );
  }, [today]);

  const firstDate = formatDate(days[0]);
  const lastDate = formatDate(days[6]);

  const {
    data: entries = [],
    isPending,
    isError,
    refetch,
  } = useQuery({
    queryKey: ["v2", "time", "entries", firstDate, lastDate],
    queryFn: () => fetchEntries(firstDate, lastDate),
  });

  const entriesByDate = useMemo(() => groupByDate(entries), [entries]);
  const weekTotal = sumSeconds(entries);

  return (
    <>
      <TimerAside text={isPending || isError ? undefined : `Week total: ${formatHoursMinutes(weekTotal)}`} />
      {/* The week grid and its dates always render; only events and totals need the API. */}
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
      <div className="fb-v2-timer-week" role="grid" aria-label="Weekly calendar">
          <div className="fb-v2-timer-week-corner">TIME</div>
          {days.map((day) => (
            <div
              key={formatDate(day)}
              className="fb-v2-timer-week-dayhead"
              data-today={formatDate(day) === todayKey}
            >
              <span>{weekdays[day.getDay()]}</span>
              <span>{day.getDate()}</span>
            </div>
          ))}

          <div className="fb-v2-timer-week-hours">
            {hourLabels.map((label) => (
              <div key={label} className="fb-v2-timer-week-hour">
                {label}
              </div>
            ))}
          </div>
          {days.map((day) => {
            const key = formatDate(day);
            return (
              <div
                key={key}
                className={`fb-v2-timer-week-col${isPending ? " fb-v2-timer-skeleton" : ""}`}
              >
                {(entriesByDate[key] ?? []).map((entry) => {
                  const box = placement(entry);
                  if (!box) return null;
                  const range = `${clockTime(entry.started_at).slice(0, 5)} – ${
                    entry.stopped_at ? clockTime(entry.stopped_at).slice(0, 5) : "Running"
                  }`;
                  const inline = box.minutes < 40;
                  return (
                    <div
                      key={entry.id}
                      className="fb-v2-timer-week-event"
                      data-inline={inline}
                      style={{ top: `${box.top}%`, height: `${box.height}%` }}
                      title={`${entry.task_title} ${range}`}
                    >
                      <strong>{entry.task_title}</strong>
                      <span>{range}</span>
                      {box.minutes >= 60 && entry.duration_seconds ? (
                        <span>{formatHoursMinutes(entry.duration_seconds)}</span>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            );
          })}

          <div className="fb-v2-timer-week-foot" />
          {days.map((day) => {
            const key = formatDate(day);
            // Figma shows a total only under days that have time logged.
            const seconds = sumSeconds(entriesByDate[key] ?? []);
            return (
              <div key={key} className="fb-v2-timer-week-total">
                {isPending || seconds === 0 ? "" : formatHoursMinutes(seconds)}
              </div>
            );
          })}
        </div>
    </>
  );
}
