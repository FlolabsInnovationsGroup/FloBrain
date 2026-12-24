/** Typed mock shapes for the Meetings list and Recordings screens. */

export const MEETING_TEAMS = [
  "Robotics",
  "Space Team",
  "UX Design",
  "Automation",
  "Front End",
  "IoT",
] as const;

export type MeetingTeam = (typeof MEETING_TEAMS)[number];

export type MeetingListAction = "join" | "remind";

export type MeetingListItem = {
  id: string;
  timeLabel: string;
  title: string;
  team: MeetingTeam;
  recurrence: string;
  linkLabel: string;
  startsAt: string;
  endsAt: string;
  extraCount: number;
  action: MeetingListAction;
};

export type MeetingRecordingItem = {
  id: string;
  title: string;
  host: string;
  team: MeetingTeam;
  recordedAt: string;
  dateLabel: string;
  durationLabel: string;
  peopleCount: number;
  summary: string;
};

export type MeetingsHomeTab = "meetings" | "recordings";

export type RecordingDateFilter = "today" | "week" | "month" | "custom";
export type RecordingSort = "newest" | "oldest";
