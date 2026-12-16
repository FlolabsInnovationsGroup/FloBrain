/** Static, typed shape for the Meetings screen. Swap the mock for API data without touching UI. */

export type MeetingRoomState = "active" | "waiting";

export type MeetingChatChannel = "group" | "personal";

export type MeetingParticipant = {
  id: string;
  name: string;
  /** Reflected by the blue (unmuted) or red (muted) badge on the participant tile. */
  muted: boolean;
};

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

export type MeetingChatMessage = {
  id: string;
  sender?: string;
  text: string;
};

export type MeetingChatGroup = {
  id: string;
  timestampLabel: string;
  messages: MeetingChatMessage[];
};

export type MeetingRoomData = {
  id: string;
  /** Waiting-screen title, e.g. "UX/UI Design Meeting". */
  title: string;
  /** Waiting-screen date line, e.g. "Fri, Dec 4, 2026 | 11:00 AM". */
  headerDateLabel: string;
  /** Active-sidebar title, e.g. "UX/UI Design". */
  sidebarTitle: string;
  /** Active-sidebar date line, e.g. "6/12/2026 11:00 A.M". */
  sidebarDateLabel: string;
  /** Scheduled time used in the waiting-stage subtitle. */
  scheduledTimeLabel: string;
  waitingStatusLabel: string;
  /** Formatted elapsed timer shown on the active screen. */
  elapsedLabel: string;
  speakerName: string;
  participants: MeetingParticipant[];
  upcomingCount: number;
  upcomingMeetings: MeetingUpcoming[];
  chatGroups: MeetingChatGroup[];
};
