/** Turns API answers into the labels the meeting screens show. */
import type {
  MeetingDetailApi,
  MeetingRecordingApi,
  UpcomingMeetingOccurrenceApi,
  UpcomingMeetingsApi,
} from "@/lib/api/meetings";
import { formatLongDate, formatShortDate, formatTime } from "./lobby/lobbyFormat";
import type { MeetingRecording } from "./lobby/lobbyTypes";
import { meetingPath } from "./meetingPaths";
import type { MeetingRoomInfo, MeetingUpcoming } from "./meetingTypes";

const STARTING_SOON_MS = 30 * 60_000;

const FREQUENCY_LABELS: Record<string, string> = {
  DAILY: "Daily",
  WEEKLY: "Weekly",
  MONTHLY: "Monthly",
  YEARLY: "Yearly",
};

/** The API's `readable` can still be a raw rule such as "FREQ=WEEKLY;BYDAY=FR". */
function recurrenceLabel(readable: string): string {
  const frequency = /FREQ=([A-Z]+)/i.exec(readable)?.[1].toUpperCase();
  return frequency ? (FREQUENCY_LABELS[frequency] ?? "Repeats") : readable;
}

function upcomingTimeLabel(startsAt: string, isLive: boolean, now: Date): string {
  const time = formatTime(startsAt);
  const start = new Date(startsAt);
  const untilStart = start.getTime() - now.getTime();
  if (isLive) return `Live now · ${time}`;
  if (untilStart >= 0 && untilStart <= STARTING_SOON_MS) return `Starting soon · ${time}`;
  if (start.toDateString() === now.toDateString()) return `Today · ${time}`;
  return `${formatShortDate(startsAt)} · ${time}`;
}

function toUpcoming(
  meeting: UpcomingMeetingOccurrenceApi,
  index: number,
  now: Date,
  origin: string
): MeetingUpcoming {
  const link =
    meeting.join_url || `${origin}${meetingPath(meeting.id, meeting.occurrence_start, "join")}`;
  return {
    // A repeating meeting appears once per session, so the id alone isn't unique.
    id: `${meeting.id}:${meeting.occurrence_start}`,
    timeLabel: upcomingTimeLabel(meeting.starts_at, meeting.is_live, now),
    title: meeting.title,
    tag: meeting.team?.name ?? "Meeting",
    recurrence: recurrenceLabel(meeting.recurrence.readable),
    linkLabel: link.replace(/^https?:\/\//, ""),
    linkUrl: link,
    highlighted: index === 0,
  };
}

export function toUpcomingList(
  upcoming: UpcomingMeetingsApi | undefined,
  now: Date = new Date(),
  origin: string = window.location.origin
): Pick<MeetingRoomInfo, "upcomingCount" | "upcomingMeetings"> {
  return {
    upcomingCount: upcoming?.total_count ?? 0,
    upcomingMeetings: (upcoming?.results ?? []).map((meeting, index) =>
      toUpcoming(meeting, index, now, origin)
    ),
  };
}

/** Seconds → "48:13" or "1:02:18". */
export function formatDuration(totalSeconds: number): string {
  const seconds = Math.max(0, Math.floor(totalSeconds));
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const rest = String(seconds % 60).padStart(2, "0");
  return hours > 0 ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}` : `${minutes}:${rest}`;
}

export function toRecording(recording: MeetingRecordingApi): MeetingRecording {
  return {
    id: String(recording.id),
    title: recording.title,
    recordedOn: recording.recorded_at,
    durationLabel: formatDuration(recording.duration_seconds ?? 0),
  };
}

export function toRoomInfo(
  meeting: MeetingDetailApi,
  upcoming: UpcomingMeetingsApi | undefined
): MeetingRoomInfo {
  const time = formatTime(meeting.starts_at);
  return {
    title: meeting.title,
    dateLabel: `${formatLongDate(meeting.starts_at)} | ${time}`,
    scheduledTimeLabel: time,
    ...toUpcomingList(upcoming),
  };
}
