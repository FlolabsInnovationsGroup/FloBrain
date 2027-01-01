/** Shapes the meeting screens render, built from API data. */

export type MeetingRoomState = "active" | "waiting";

export type MeetingChatChannel = "group" | "personal";

export type MeetingUpcoming = {
  id: string;
  /** Shown above the title. The first/starting-soon item is accented blue. */
  timeLabel: string;
  title: string;
  tag: string;
  recurrence: string;
  /** Truncated label shown inside the sidebar card. */
  linkLabel: string;
  /** Full URL copied by the Copy button. */
  linkUrl: string;
  highlighted?: boolean;
};

/** Meeting details shown around the call. */
export type MeetingRoomInfo = {
  title: string;
  /** Waiting-screen date line, e.g. "Fri, Dec 4, 2026 | 11:00 AM". */
  dateLabel: string;
  /** Scheduled time used in the waiting-stage subtitle. */
  scheduledTimeLabel: string;
  upcomingCount: number;
  upcomingMeetings: readonly MeetingUpcoming[];
};
