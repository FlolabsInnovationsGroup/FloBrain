"use client";

import { useState } from "react";
import { Download, ExternalLink, Plus, Repeat, Users, Video } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  calendarKeys,
  downloadCalendarFeed,
  fetchUpcomingMeetings,
  rsvpCalendarEvent,
  safeExternalUrl,
  type CalendarEventApi,
  type RsvpResponse,
  type UpcomingMeetingApi,
} from "@/lib/api/calendar";
import { apiErrorMessage } from "@/lib/api/common";
import { InlineMessage } from "../../calendar/components/CalendarModal";
import { EventDetailDialog, RESPONSE_LABELS } from "../../calendar/components/EventDetailDialog";
import { EventFormDialog } from "../../calendar/components/EventFormDialog";
import { toDateKey } from "../../calendar/components/eventForm";

const RANGE_OPTIONS = [7, 14, 30, 90] as const;
const LIMIT = 50;

const RSVP_BUTTONS: { value: RsvpResponse; label: string }[] = [
  { value: "accepted", label: "Accept" },
  { value: "tentative", label: "Maybe" },
  { value: "declined", label: "Decline" },
];

type Dialog =
  | { kind: "form"; event?: CalendarEventApi }
  | { kind: "detail"; event: CalendarEventApi; notice?: string | null }
  | null;

function formatWhen(meeting: UpcomingMeetingApi): { day: string; time: string } {
  const start = new Date(meeting.occurrence_start);
  const end = new Date(meeting.occurrence_end);
  if (Number.isNaN(start.getTime())) return { day: meeting.date, time: "" };
  const day = start.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
  if (meeting.all_day) return { day, time: "All day" };
  const fmt = (d: Date) => d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  return { day, time: Number.isNaN(end.getTime()) ? fmt(start) : `${fmt(start)} - ${fmt(end)}` };
}

/** Upcoming meetings (GET /api/calendar/meetings/upcoming/) with RSVP, join and export. */
export function MeetingsOverview() {
  const queryClient = useQueryClient();
  const [days, setDays] = useState<number>(14);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [feedError, setFeedError] = useState<string | null>(null);

  const upcoming = useQuery({
    queryKey: calendarKeys.upcoming(days, LIMIT),
    queryFn: () => fetchUpcomingMeetings(days, LIMIT),
    refetchInterval: 60_000,
  });

  const rsvp = useMutation({
    mutationFn: ({ id, response }: { id: number; response: RsvpResponse }) => rsvpCalendarEvent(id, response),
    onSuccess: (updated) => {
      queryClient.setQueryData(calendarKeys.event(updated.id), updated);
      void queryClient.invalidateQueries({ queryKey: calendarKeys.events });
    },
  });

  const feed = useMutation({
    mutationFn: () => {
      const from = new Date();
      const to = new Date(from.getFullYear(), from.getMonth(), from.getDate() + days);
      return downloadCalendarFeed({ from: toDateKey(from), to: toDateKey(to) });
    },
    onMutate: () => setFeedError(null),
    onError: (error) => setFeedError(apiErrorMessage(error, "Could not export your calendar.")),
  });

  function handleSaved(saved: CalendarEventApi) {
    setDialog(
      saved.conferencing_error
        ? { kind: "detail", event: saved, notice: `Saved, but the video call wasn't set up: ${saved.conferencing_error}` }
        : null
    );
  }

  const meetings = upcoming.data ?? [];

  return (
    <div className="flex h-full min-h-[560px] flex-col gap-4" style={{ color: "var(--fb-v2-text)" }}>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4" style={{ borderColor: "var(--fb-v2-border)" }}>
        <div className="flex items-center gap-3">
          <p className="text-sm" style={{ color: "var(--fb-v2-text-muted)" }}>
            Your upcoming meetings
          </p>
          <label className="flex items-center gap-2 text-xs" style={{ color: "var(--fb-v2-text-muted)" }}>
            <span className="sr-only">Time range</span>
            <select
              value={days}
              onChange={(event) => setDays(Number(event.target.value))}
              className="fb-v2-input !w-auto !py-1 !text-xs"
            >
              {RANGE_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  Next {option} days
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => feed.mutate()}
            disabled={feed.isPending}
            className="flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-xs font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-accent-subtle)] active:scale-95 disabled:opacity-60"
            style={{ borderColor: "var(--fb-v2-border)" }}
          >
            <Download size={14} />
            {feed.isPending ? "Exporting..." : "Export (.ics)"}
          </button>
          <button
            type="button"
            onClick={() => setDialog({ kind: "form" })}
            className="flex cursor-pointer items-center gap-2 rounded-md px-4 py-2 text-xs font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-accent-hover)] active:scale-95"
            style={{ background: "var(--fb-v2-accent)", color: "var(--fb-v2-on-accent)" }}
          >
            <Plus size={15} />
            New Meeting
          </button>
        </div>
      </div>

      {feedError && <InlineMessage tone="error">{feedError}</InlineMessage>}
      {rsvp.isError && <InlineMessage tone="error">{apiErrorMessage(rsvp.error)}</InlineMessage>}

      <section
        className="flex min-h-[420px] flex-col rounded-lg border"
        style={{ background: "var(--fb-v2-surface)", borderColor: "var(--fb-v2-border)" }}
        aria-busy={upcoming.isLoading}
      >
        {upcoming.isLoading && (
          <p className="px-4 py-10 text-center text-xs" style={{ color: "var(--fb-v2-text-subtle)" }}>
            Loading meetings...
          </p>
        )}
        {upcoming.isError && (
          <div className="flex flex-col items-center gap-2 px-4 py-10 text-xs" style={{ color: "var(--fb-v2-error)" }}>
            <p role="alert">{apiErrorMessage(upcoming.error, "Could not load your meetings.")}</p>
            <button type="button" onClick={() => void upcoming.refetch()} className="cursor-pointer underline">
              Retry
            </button>
          </div>
        )}
        {upcoming.isSuccess && meetings.length === 0 && (
          <div className="flex flex-col items-center gap-2 px-4 py-10 text-center text-xs" style={{ color: "var(--fb-v2-text-subtle)" }}>
            <Video size={22} aria-hidden />
            <p>No meetings in the next {days} days.</p>
          </div>
        )}

        {meetings.length > 0 && (
          <ul aria-label="Upcoming meetings">
            {meetings.map((meeting) => {
              const when = formatWhen(meeting);
              const joinUrl = safeExternalUrl(meeting.conferencing?.join_url);
              const pending = rsvp.isPending && rsvp.variables?.id === meeting.id;
              return (
                <li
                  key={meeting.occurrence_key}
                  className="flex flex-wrap items-center gap-3 border-b px-4 py-3 last:border-b-0"
                  style={{ borderColor: "var(--fb-v2-border)" }}
                >
                  <div className="w-28 shrink-0 text-xs">
                    <p className="font-semibold">{when.day}</p>
                    <p style={{ color: "var(--fb-v2-text-muted)" }}>{when.time}</p>
                  </div>

                  <button
                    type="button"
                    onClick={() => setDialog({ kind: "detail", event: meeting })}
                    className="min-w-0 flex-1 cursor-pointer text-left"
                  >
                    <span className="flex items-center gap-2">
                      <span className="truncate text-sm font-semibold hover:underline">{meeting.title}</span>
                      {meeting.is_live && (
                        <span
                          className="shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold"
                          style={{ background: "var(--fb-v2-error-subtle)", color: "var(--fb-v2-error)" }}
                        >
                          Live
                        </span>
                      )}
                      {meeting.is_recurring && <Repeat size={12} aria-label="Recurring" />}
                    </span>
                    <span className="mt-0.5 flex items-center gap-2 text-[11px]" style={{ color: "var(--fb-v2-text-muted)" }}>
                      <span className="truncate">{meeting.is_organizer ? "You organize" : `By ${meeting.organizer?.name}`}</span>
                      <span className="flex items-center gap-1">
                        <Users size={11} aria-hidden />
                        {meeting.attendee_count}
                      </span>
                      {!meeting.is_organizer && meeting.my_response && <span>· {RESPONSE_LABELS[meeting.my_response]}</span>}
                    </span>
                  </button>

                  {!meeting.is_organizer && (
                    <div className="flex gap-1" role="group" aria-label={`RSVP to ${meeting.title}`}>
                      {RSVP_BUTTONS.map((option) => {
                        const active = meeting.my_response === option.value;
                        return (
                          <button
                            key={option.value}
                            type="button"
                            aria-pressed={active}
                            disabled={pending}
                            onClick={() => rsvp.mutate({ id: meeting.id, response: option.value })}
                            className="cursor-pointer rounded-md border px-2 py-1 text-[11px] font-semibold transition-all duration-200 hover:border-[var(--fb-v2-accent)] disabled:opacity-60"
                            style={{
                              background: active ? "var(--fb-v2-accent)" : "transparent",
                              color: active ? "var(--fb-v2-on-accent)" : "var(--fb-v2-text)",
                              borderColor: active ? "var(--fb-v2-accent)" : "var(--fb-v2-border)",
                            }}
                          >
                            {option.label}
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {joinUrl && (
                    <a
                      href={joinUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center gap-1 rounded-md px-3 py-1.5 text-[11px] font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-accent-hover)]"
                      style={{ background: "var(--fb-v2-accent)", color: "var(--fb-v2-on-accent)" }}
                    >
                      Join <ExternalLink size={11} aria-hidden />
                    </a>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {dialog?.kind === "form" && (
        <EventFormDialog
          event={dialog.event}
          defaultDate={toDateKey(new Date())}
          defaultType="meeting"
          onClose={() => setDialog(null)}
          onSaved={handleSaved}
        />
      )}
      {dialog?.kind === "detail" && (
        <EventDetailDialog
          event={dialog.event}
          notice={dialog.notice}
          onClose={() => setDialog(null)}
          onEdit={(event) => setDialog({ kind: "form", event })}
        />
      )}
    </div>
  );
}
