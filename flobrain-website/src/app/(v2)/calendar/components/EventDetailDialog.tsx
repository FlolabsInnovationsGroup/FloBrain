"use client";

import { useState } from "react";
import { Bell, CalendarDays, Clock, Download, ExternalLink, MapPin, Pencil, Repeat, Trash2, Users, UsersRound, Video } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  PROVIDER_LABELS,
  calendarKeys,
  deleteCalendarEvent,
  downloadEventIcs,
  fetchCalendarEvent,
  recordAttendance,
  rsvpCalendarEvent,
  safeExternalUrl,
  type AttendeeResponse,
  type CalendarEventApi,
  type RsvpResponse,
} from "@/lib/api/calendar";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import { fetchTeams, teamsKeys } from "@/lib/api/teams";
import { CalendarModal, InlineMessage } from "./CalendarModal";
import { describeRecurrence, formatDayLabel, formatTimeRange, hasStarted, typeColor, typeLabel } from "./display";
import { formatReminder, normalizeReminders } from "./eventForm";

type EventDetailDialogProps = {
  event: CalendarEventApi;
  onClose: () => void;
  onEdit: (event: CalendarEventApi) => void;
  /** Shown once after a save when the provider call failed. */
  notice?: string | null;
};

export const RESPONSE_LABELS: Record<AttendeeResponse, string> = {
  accepted: "Going",
  tentative: "Maybe",
  declined: "Not going",
  needs_action: "No reply",
};

const RSVP_OPTIONS: { value: RsvpResponse; label: string }[] = [
  { value: "accepted", label: "Accept" },
  { value: "tentative", label: "Maybe" },
  { value: "declined", label: "Decline" },
];

type AttendanceDraft = Record<string, boolean | null>;

/** Event details with RSVP, attendance, .ics download and organizer actions. */
export function EventDetailDialog({ event: listEvent, onClose, onEdit, notice }: EventDetailDialogProps) {
  const queryClient = useQueryClient();
  const detail = useQuery({
    queryKey: calendarKeys.event(listEvent.id),
    queryFn: () => fetchCalendarEvent(listEvent.id),
    placeholderData: listEvent,
  });
  // Keep the occurrence date/time from the list row; everything else from the series.
  const event: CalendarEventApi = detail.data ? { ...detail.data, date: listEvent.date } : listEvent;

  const teams = useQuery({
    queryKey: teamsKeys.all,
    queryFn: fetchTeams,
    enabled: event.team_id != null,
  });
  const teamName = event.team_id == null ? null : teams.data?.find((team) => team.id === event.team_id)?.name ?? null;
  const reminders = normalizeReminders(event.reminders ?? []);

  const [attendanceDraft, setAttendanceDraft] = useState<AttendanceDraft | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  function applyUpdate(updated: CalendarEventApi) {
    queryClient.setQueryData(calendarKeys.event(updated.id), updated);
    void queryClient.invalidateQueries({ queryKey: calendarKeys.events });
  }

  const rsvp = useMutation({
    mutationFn: (response: RsvpResponse) => rsvpCalendarEvent(event.id, response),
    onSuccess: applyUpdate,
  });

  const attendance = useMutation({
    mutationFn: (draft: AttendanceDraft) =>
      recordAttendance(
        event.id,
        Object.entries(draft).map(([user_id, attended]) => ({ user_id, attended }))
      ),
    onSuccess: (updated) => {
      applyUpdate(updated);
      setAttendanceDraft(null);
    },
  });

  const remove = useMutation({
    mutationFn: () => deleteCalendarEvent(event.id),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: calendarKeys.event(event.id) });
      void queryClient.invalidateQueries({ queryKey: calendarKeys.events });
      onClose();
    },
  });

  const download = useMutation({
    mutationFn: () => downloadEventIcs(event.id),
    onMutate: () => setDownloadError(null),
    onError: (error) => setDownloadError(apiErrorMessage(error, "Could not download the calendar file.")),
  });

  const joinUrl = safeExternalUrl(event.conferencing?.join_url);
  const invitees = (event.attendees ?? []).filter((attendee) => !attendee.is_organizer);
  const isMeeting = event.event_type === "meeting";
  const canRecordAttendance = event.is_organizer && isMeeting && invitees.length > 0 && hasStarted(event);
  const draft: AttendanceDraft =
    attendanceDraft ?? Object.fromEntries(invitees.map((attendee) => [attendee.id, attendee.attended]));

  function confirmDelete() {
    const message = event.is_recurring
      ? "Delete this event and every occurrence in the series?"
      : "Are you sure you want to delete this event?";
    if (window.confirm(message)) remove.mutate();
  }

  const mutationError = [rsvp, attendance, remove].find((mutation) => mutation.isError)?.error;

  return (
    <CalendarModal
      title={event.title}
      onClose={onClose}
      maxWidth="500px"
      footer={
        <>
          <div className="flex gap-2">
            {event.is_organizer && (
              <button
                type="button"
                onClick={confirmDelete}
                disabled={remove.isPending}
                className="flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-xs font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-error-subtle)] active:scale-95 disabled:opacity-60"
                style={{ borderColor: "var(--fb-v2-error)", color: "var(--fb-v2-error)" }}
              >
                <Trash2 size={14} />
                {remove.isPending ? "Deleting..." : "Delete"}
              </button>
            )}
            <button
              type="button"
              onClick={() => download.mutate()}
              disabled={download.isPending}
              className="flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-xs font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-accent-subtle)] active:scale-95 disabled:opacity-60"
              style={{ borderColor: "var(--fb-v2-border)" }}
            >
              <Download size={14} />
              .ics
            </button>
          </div>
          {event.is_organizer && (
            <button
              type="button"
              onClick={() => onEdit(event)}
              className="flex cursor-pointer items-center gap-2 rounded-md px-4 py-2 text-xs font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-accent-hover)] active:scale-95"
              style={{ background: "var(--fb-v2-accent)", color: "var(--fb-v2-on-accent)" }}
            >
              <Pencil size={14} />
              Edit
            </button>
          )}
        </>
      }
    >
      {notice && <InlineMessage tone="info">{notice}</InlineMessage>}
      {detail.isError && apiErrorStatus(detail.error) === 404 && (
        <InlineMessage tone="error">This event no longer exists or was shared with someone else.</InlineMessage>
      )}
      {mutationError !== undefined && <InlineMessage tone="error">{apiErrorMessage(mutationError)}</InlineMessage>}
      {downloadError && <InlineMessage tone="error">{downloadError}</InlineMessage>}

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span
          className="rounded px-2 py-0.5 text-[11px] font-semibold"
          style={{ background: typeColor(event.event_type), color: "var(--fb-v2-on-accent)" }}
        >
          {typeLabel(event.event_type)}
        </span>
        <span style={{ color: "var(--fb-v2-text-muted)" }}>Organized by {event.is_organizer ? "you" : event.organizer?.name}</span>
      </div>

      <ul className="space-y-1.5 text-xs" style={{ color: "var(--fb-v2-text-muted)" }}>
        <li className="flex items-center gap-2">
          <CalendarDays size={14} aria-hidden />
          {formatDayLabel(event.date)}
        </li>
        <li className="flex items-center gap-2">
          <Clock size={14} aria-hidden />
          {formatTimeRange(event)}
          {event.timezone && <span style={{ color: "var(--fb-v2-text-subtle)" }}>({event.timezone})</span>}
        </li>
        {event.is_recurring && (
          <li className="flex items-center gap-2">
            <Repeat size={14} aria-hidden />
            {describeRecurrence(event.recurrence)}
          </li>
        )}
        {event.location && (
          <li className="flex items-center gap-2">
            <MapPin size={14} aria-hidden />
            {event.location}
          </li>
        )}
        {reminders.length > 0 && (
          <li className="flex items-center gap-2">
            <Bell size={14} aria-hidden />
            <span>Reminders: {reminders.map(formatReminder).join(", ")}</span>
          </li>
        )}
        {event.team_id != null && (
          <li className="flex items-center gap-2">
            <UsersRound size={14} aria-hidden />
            <span>Team: {teamName ?? (teams.isPending ? "Loading..." : "A team you're not in")}</span>
          </li>
        )}
      </ul>

      {event.description && (
        <p className="whitespace-pre-wrap break-words text-xs" style={{ color: "var(--fb-v2-text)" }}>
          {event.description}
        </p>
      )}

      {event.conferencing && event.conferencing.provider !== "none" && (
        <div className="space-y-1 rounded-md border p-3 text-xs" style={{ borderColor: "var(--fb-v2-border)" }}>
          <p className="flex items-center gap-2 font-semibold">
            <Video size={14} aria-hidden />
            {PROVIDER_LABELS[event.conferencing.provider]}
          </p>
          {joinUrl ? (
            <a
              href={joinUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-semibold underline"
              style={{ color: "var(--fb-v2-accent)" }}
            >
              Join meeting <ExternalLink size={12} aria-hidden />
            </a>
          ) : (
            <p style={{ color: "var(--fb-v2-text-subtle)" }}>No join link yet.</p>
          )}
          {event.conferencing.passcode && <p style={{ color: "var(--fb-v2-text-muted)" }}>Passcode: {event.conferencing.passcode}</p>}
        </div>
      )}

      {!event.is_organizer && (
        <div className="space-y-1.5">
          <p className="text-[11px] font-semibold" style={{ color: "var(--fb-v2-text-muted)" }}>
            Your response
          </p>
          <div className="flex gap-2" role="group" aria-label="RSVP">
            {RSVP_OPTIONS.map((option) => {
              const active = event.my_response === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={active}
                  disabled={rsvp.isPending}
                  onClick={() => rsvp.mutate(option.value)}
                  className="flex-1 cursor-pointer rounded-md border px-3 py-2 text-xs font-semibold transition-all duration-200 hover:border-[var(--fb-v2-accent)] active:scale-95 disabled:opacity-60"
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
        </div>
      )}

      {invitees.length > 0 && (
        <div className="space-y-1.5">
          <p className="flex items-center gap-2 text-[11px] font-semibold" style={{ color: "var(--fb-v2-text-muted)" }}>
            <Users size={13} aria-hidden />
            {canRecordAttendance ? "Attendance" : `Invitees (${invitees.length})`}
          </p>
          <ul className="divide-y rounded-md border" style={{ borderColor: "var(--fb-v2-border)" }}>
            {invitees.map((attendee) => (
              <li key={attendee.id} className="flex items-center gap-2 px-3 py-2 text-xs" style={{ borderColor: "var(--fb-v2-border)" }}>
                <span
                  className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[9px] font-semibold"
                  style={{ background: "var(--fb-v2-accent-subtle)", color: "var(--fb-v2-text)" }}
                  aria-hidden
                >
                  {attendee.initials}
                </span>
                <span className="min-w-0 flex-1 truncate">{attendee.name}</span>
                {canRecordAttendance ? (
                  <span className="flex gap-1" role="group" aria-label={`Attendance for ${attendee.name}`}>
                    {(
                      [
                        { value: true, label: "Present" },
                        { value: false, label: "Absent" },
                      ] as const
                    ).map((option) => {
                      const active = draft[attendee.id] === option.value;
                      return (
                        <button
                          key={option.label}
                          type="button"
                          aria-pressed={active}
                          onClick={() =>
                            setAttendanceDraft({ ...draft, [attendee.id]: active ? null : option.value })
                          }
                          className="cursor-pointer rounded border px-2 py-0.5 text-[10px] font-semibold transition-colors"
                          style={{
                            background: active
                              ? option.value
                                ? "var(--fb-v2-success-subtle)"
                                : "var(--fb-v2-error-subtle)"
                              : "transparent",
                            color: active ? (option.value ? "var(--fb-v2-success)" : "var(--fb-v2-error)") : "var(--fb-v2-text-muted)",
                            borderColor: "var(--fb-v2-border)",
                          }}
                        >
                          {option.label}
                        </button>
                      );
                    })}
                  </span>
                ) : (
                  <span className="text-[11px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
                    {RESPONSE_LABELS[attendee.response_status]}
                  </span>
                )}
              </li>
            ))}
          </ul>
          {canRecordAttendance && (
            <div className="flex items-center justify-between gap-2">
              <p className="text-[10px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
                Click again to clear a mark.
              </p>
              <button
                type="button"
                disabled={attendanceDraft === null || attendance.isPending}
                onClick={() => attendanceDraft && attendance.mutate(attendanceDraft)}
                className="cursor-pointer rounded-md px-3 py-1.5 text-[11px] font-semibold transition-all duration-200 active:scale-95 disabled:cursor-not-allowed disabled:opacity-50"
                style={{ background: "var(--fb-v2-accent)", color: "var(--fb-v2-on-accent)" }}
              >
                {attendance.isPending ? "Saving..." : "Save attendance"}
              </button>
            </div>
          )}
          {attendance.isSuccess && attendanceDraft === null && <InlineMessage tone="success">Attendance saved.</InlineMessage>}
        </div>
      )}
    </CalendarModal>
  );
}
