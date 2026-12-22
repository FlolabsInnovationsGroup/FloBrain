"use client";

import { useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Bell, Check } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CALENDAR_LIMITS,
  PROVIDER_LABELS,
  calendarKeys,
  createCalendarEvent,
  updateCalendarEvent,
  type CalendarEventApi,
  type CalendarEventType,
  type ConferenceProvider,
} from "@/lib/api/calendar";
import { apiErrorMessage, apiFieldErrors } from "@/lib/api/common";
import { fetchTeams, teamsKeys } from "@/lib/api/teams";
import { AttendeePicker } from "./AttendeePicker";
import { CalendarModal, InlineMessage } from "./CalendarModal";
import {
  REMINDER_PRESETS,
  buildEventPayload,
  emptyEventForm,
  formatReminder,
  formFromEvent,
  normalizeReminders,
  toggleReminder,
  validateEventForm,
  type EventFormErrors,
  type EventFormValues,
  type RecurrenceFreq,
} from "./eventForm";

type EventFormDialogProps = {
  /** The event to edit; omit to create one. */
  event?: CalendarEventApi;
  defaultDate: string;
  defaultType?: CalendarEventType;
  onClose: () => void;
  onSaved?: (event: CalendarEventApi) => void;
};

const TYPE_OPTIONS: { value: CalendarEventType; label: string }[] = [
  { value: "meeting", label: "Meeting" },
  { value: "work", label: "Work" },
  { value: "life", label: "Life" },
];

const REPEAT_OPTIONS: { value: RecurrenceFreq; label: string }[] = [
  { value: "", label: "Does not repeat" },
  { value: "DAILY", label: "Every day" },
  { value: "WEEKLY", label: "Every week" },
  { value: "MONTHLY", label: "Every month" },
];

function Field({ label, htmlFor, error, children }: { label: string; htmlFor: string; error?: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <label htmlFor={htmlFor} className="text-[11px] font-semibold" style={{ color: "var(--fb-v2-text-muted)" }}>
        {label}
      </label>
      {children}
      {error && (
        <p className="text-[11px]" style={{ color: "var(--fb-v2-error)" }}>
          {error}
        </p>
      )}
    </div>
  );
}

/** Create or edit an event / meeting (POST or PATCH /api/calendar/events/). */
export function EventFormDialog({ event, defaultDate, defaultType = "work", onClose, onSaved }: EventFormDialogProps) {
  const queryClient = useQueryClient();
  const [initial] = useState<EventFormValues | undefined>(() => (event ? formFromEvent(event) : undefined));
  const [values, setValues] = useState<EventFormValues>(() => initial ?? emptyEventForm(defaultDate, defaultType));
  const [errors, setErrors] = useState<EventFormErrors>({});

  const save = useMutation({
    mutationFn: (current: EventFormValues) => {
      const payload = buildEventPayload(current, initial);
      return event ? updateCalendarEvent(event.id, payload) : createCalendarEvent(payload);
    },
    onSuccess: (saved) => {
      queryClient.setQueryData(calendarKeys.event(saved.id), saved);
      void queryClient.invalidateQueries({ queryKey: calendarKeys.events });
      onSaved?.(saved);
    },
    onError: (error) => {
      // Show the backend's field errors next to the matching inputs.
      const fields = apiFieldErrors(error);
      const mapped: EventFormErrors = {};
      if (fields.reminders) mapped.reminders = fields.reminders;
      if (fields.team_id) mapped.teamId = fields.team_id;
      if (Object.keys(mapped).length) setErrors((previous) => ({ ...previous, ...mapped }));
    },
  });

  const teams = useQuery({ queryKey: teamsKeys.all, queryFn: fetchTeams });
  const teamOptions = teams.data ?? [];
  const teamMissing = values.teamId !== "" && !teamOptions.some((team) => String(team.id) === values.teamId);
  // Presets plus any other value the event already has (e.g. 45 min set elsewhere).
  const reminderChoices = normalizeReminders([...REMINDER_PRESETS, ...values.reminders]);
  const reminderLimitReached = values.reminders.length >= CALENDAR_LIMITS.reminders;

  function set<K extends keyof EventFormValues>(key: K, value: EventFormValues[K]) {
    setValues((previous) => ({ ...previous, [key]: value }));
    setErrors((previous) => ({ ...previous, [key]: undefined }));
  }

  function changeType(next: CalendarEventType) {
    setValues((previous) => ({
      ...previous,
      eventType: next,
      // New meetings default to Zoom; other event types have no call.
      provider: !event && next === "meeting" && previous.provider === "none" && !previous.joinUrl ? "zoom" : previous.provider,
    }));
  }

  function submit(formEvent: FormEvent<HTMLFormElement>) {
    formEvent.preventDefault();
    const found = validateEventForm(values);
    setErrors(found);
    if (Object.values(found).some(Boolean)) return;
    save.mutate(values);
  }

  const isMeeting = values.eventType === "meeting";
  const managedZoom = Boolean(event?.conferencing?.managed);

  return (
    <CalendarModal
      title={event ? (isMeeting ? "Edit Meeting" : "Edit Event") : isMeeting ? "New Meeting" : "New Event"}
      onClose={onClose}
      onSubmit={submit}
      footer={
        <>
          <button
            type="button"
            onClick={onClose}
            className="cursor-pointer rounded-md border px-4 py-2 text-xs font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-accent-subtle)] active:scale-95"
            style={{ borderColor: "var(--fb-v2-border)" }}
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={save.isPending}
            className="flex cursor-pointer items-center gap-2 rounded-md px-5 py-2 text-xs font-semibold transition-all duration-200 hover:bg-[var(--fb-v2-accent-hover)] active:scale-95 disabled:cursor-not-allowed disabled:opacity-60"
            style={{ background: "var(--fb-v2-accent)", color: "var(--fb-v2-on-accent)" }}
          >
            <Check size={14} />
            {save.isPending ? "Saving..." : "Save"}
          </button>
        </>
      }
    >
      {save.isError && <InlineMessage tone="error">{apiErrorMessage(save.error)}</InlineMessage>}

      <Field label="Event Name" htmlFor="cal-title" error={errors.title}>
        <input
          id="cal-title"
          value={values.title}
          maxLength={CALENDAR_LIMITS.title}
          onChange={(e) => set("title", e.target.value)}
          placeholder="e.g. Design review"
          className="fb-v2-input"
          aria-invalid={Boolean(errors.title)}
        />
      </Field>

      <Field label="Event Type" htmlFor="cal-type">
        <select
          id="cal-type"
          value={values.eventType}
          onChange={(e) => changeType(e.target.value as CalendarEventType)}
          className="fb-v2-input"
        >
          {TYPE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </Field>

      <Field label="Date" htmlFor="cal-date" error={errors.date}>
        <input
          id="cal-date"
          type="date"
          value={values.date}
          onChange={(e) => set("date", e.target.value)}
          className="fb-v2-input"
        />
      </Field>

      <label className="flex items-center gap-2 text-xs">
        <input
          type="checkbox"
          checked={values.allDay}
          onChange={(e) => set("allDay", e.target.checked)}
          className="h-4 w-4 cursor-pointer accent-[var(--fb-v2-accent)]"
        />
        All day
      </label>

      {!values.allDay && (
        <div className="grid grid-cols-2 gap-3">
          <Field label="Start time" htmlFor="cal-start" error={errors.startTime}>
            <input
              id="cal-start"
              type="time"
              value={values.startTime}
              onChange={(e) => set("startTime", e.target.value)}
              className="fb-v2-input"
            />
          </Field>
          <Field label="End time" htmlFor="cal-end" error={errors.endTime}>
            <input
              id="cal-end"
              type="time"
              value={values.endTime}
              onChange={(e) => set("endTime", e.target.value)}
              className="fb-v2-input"
            />
          </Field>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
        <Field label="Repeat" htmlFor="cal-repeat">
          <select
            id="cal-repeat"
            value={values.recurrenceFreq}
            onChange={(e) => set("recurrenceFreq", e.target.value as RecurrenceFreq)}
            className="fb-v2-input"
          >
            {REPEAT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
            {values.recurrenceRaw && initial?.recurrenceFreq === "CUSTOM" && <option value="CUSTOM">Custom rule (keep)</option>}
          </select>
        </Field>
        {values.recurrenceFreq && values.recurrenceFreq !== "CUSTOM" && (
          <Field label="Repeat until (optional)" htmlFor="cal-until" error={errors.recurrenceUntil}>
            <input
              id="cal-until"
              type="date"
              value={values.recurrenceUntil}
              min={values.date}
              onChange={(e) => set("recurrenceUntil", e.target.value)}
              className="fb-v2-input"
            />
          </Field>
        )}
      </div>
      {event?.is_recurring && (
        <p className="text-[11px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
          Changes apply to every occurrence of this series.
        </p>
      )}

      <Field label="Location (optional)" htmlFor="cal-location" error={errors.location}>
        <input
          id="cal-location"
          value={values.location}
          maxLength={CALENDAR_LIMITS.location}
          onChange={(e) => set("location", e.target.value)}
          placeholder="e.g. Room 2"
          className="fb-v2-input"
        />
      </Field>

      <Field label="Description (optional)" htmlFor="cal-description" error={errors.description}>
        <textarea
          id="cal-description"
          value={values.description}
          maxLength={CALENDAR_LIMITS.description}
          onChange={(e) => set("description", e.target.value)}
          rows={3}
          className="fb-v2-input resize-y"
        />
      </Field>

      <div className="space-y-1">
        <p id="cal-reminders-label" className="flex items-center gap-1.5 text-[11px] font-semibold" style={{ color: "var(--fb-v2-text-muted)" }}>
          <Bell size={12} aria-hidden />
          Remind me (optional)
        </p>
        <div role="group" aria-labelledby="cal-reminders-label" className="flex flex-wrap gap-1.5">
          {reminderChoices.map((minutes) => {
            const active = values.reminders.includes(minutes);
            return (
              <button
                key={minutes}
                type="button"
                aria-pressed={active}
                disabled={!active && reminderLimitReached}
                onClick={() => set("reminders", toggleReminder(values.reminders, minutes))}
                className="cursor-pointer rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-colors hover:border-[var(--fb-v2-accent)] disabled:cursor-not-allowed disabled:opacity-50"
                style={{
                  background: active ? "var(--fb-v2-accent)" : "transparent",
                  color: active ? "var(--fb-v2-on-accent)" : "var(--fb-v2-text)",
                  borderColor: active ? "var(--fb-v2-accent)" : "var(--fb-v2-border)",
                }}
              >
                {formatReminder(minutes)}
              </button>
            );
          })}
        </div>
        <p className="text-[11px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
          {reminderLimitReached
            ? `Up to ${CALENDAR_LIMITS.reminders} reminders.`
            : "Reminders are saved with the event and included in its .ics file for your calendar app."}
        </p>
        {errors.reminders && (
          <p className="text-[11px]" style={{ color: "var(--fb-v2-error)" }}>
            {errors.reminders}
          </p>
        )}
      </div>

      <Field label="Team (optional)" htmlFor="cal-team" error={errors.teamId}>
        <select
          id="cal-team"
          value={values.teamId}
          onChange={(e) => set("teamId", e.target.value)}
          className="fb-v2-input"
          disabled={teams.isPending && values.teamId === ""}
        >
          <option value="">{teams.isPending ? "Loading teams..." : "No team"}</option>
          {teamOptions.map((team) => (
            <option key={team.id} value={String(team.id)}>
              {team.name}
            </option>
          ))}
          {teamMissing && <option value={values.teamId}>Current team</option>}
        </select>
      </Field>
      {teams.isError && (
        <p className="text-[11px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
          Couldn&apos;t load your teams. You can still save without one.
        </p>
      )}

      {isMeeting && (
        <>
          <AttendeePicker
            value={values.attendees}
            onChange={(next) => set("attendees", next)}
            max={CALENDAR_LIMITS.attendees}
            error={errors.attendees}
          />

          <Field label="Video call" htmlFor="cal-provider">
            <select
              id="cal-provider"
              value={values.provider}
              onChange={(e) => set("provider", e.target.value as ConferenceProvider)}
              className="fb-v2-input"
            >
              {(Object.keys(PROVIDER_LABELS) as ConferenceProvider[]).map((provider) => (
                <option key={provider} value={provider}>
                  {PROVIDER_LABELS[provider]}
                </option>
              ))}
            </select>
          </Field>

          {values.provider !== "none" && (
            <>
              <Field
                label={values.provider === "zoom" ? "Zoom link (optional)" : "Meeting link"}
                htmlFor="cal-join-url"
                error={errors.joinUrl}
              >
                <input
                  id="cal-join-url"
                  type="url"
                  inputMode="url"
                  value={values.joinUrl}
                  maxLength={CALENDAR_LIMITS.joinUrl}
                  onChange={(e) => set("joinUrl", e.target.value)}
                  placeholder="https://"
                  className="fb-v2-input"
                  aria-invalid={Boolean(errors.joinUrl)}
                />
              </Field>
              {values.provider === "zoom" && !values.joinUrl.trim() && (
                <p className="text-[11px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
                  Leave the link empty and FloBrain creates the Zoom meeting for you (when Zoom is connected).
                </p>
              )}
              {managedZoom && (
                <p className="text-[11px]" style={{ color: "var(--fb-v2-text-subtle)" }}>
                  This Zoom meeting was created by FloBrain and is kept in sync when you change the time.
                </p>
              )}
              <Field label="Passcode (optional)" htmlFor="cal-passcode" error={errors.passcode}>
                <input
                  id="cal-passcode"
                  value={values.passcode}
                  maxLength={CALENDAR_LIMITS.passcode}
                  onChange={(e) => set("passcode", e.target.value)}
                  className="fb-v2-input"
                  autoComplete="off"
                />
              </Field>
            </>
          )}
        </>
      )}
    </CalendarModal>
  );
}
