// Static mock for the Meetings list (945-4542) and Recordings (947-5422) frames.
// TODO(api): replace with the meetings list, calendar and recordings endpoints.
import type { MeetingUpcoming } from "../meetingTypes";
import type { MeetingListItem, MeetingRecordingItem, MeetingTeam } from "./homeTypes";

export const MEETINGS_HOME_DATE_LABEL = "Fri, Dec 4, 2026";
export const MEETINGS_HOME_TODAY = "2026-12-04";
export const MEETINGS_CALENDAR_MONTH = { year: 2026, month: 11, selectedDay: 4 };

export const MOCK_UPCOMING_COUNT = 20;

export const MOCK_UPCOMING_MEETINGS: readonly MeetingUpcoming[] = [
  {
    id: "multi-modal-perception",
    timeLabel: "Starting soon · 10:30 AM",
    title: "Multi-Modal Perception",
    tag: "Robotics",
    recurrence: "Every Fri",
    linkLabel: "zoom.us/j/1234...",
    linkUrl: "https://zoom.us/j/1234",
    highlighted: true,
  },
  {
    id: "space-team-sync",
    timeLabel: "Today · 12:00 PM",
    title: "Space Team Sync",
    tag: "Space Team",
    recurrence: "Every Fri",
    linkLabel: "zoom.us/j/2345...",
    linkUrl: "https://zoom.us/j/2345",
  },
  {
    id: "ux-ui-design-review",
    timeLabel: "Mon Dec 7 · 11:00 AM",
    title: "UX/UI Design Review",
    tag: "UX Design",
    recurrence: "Every Mon",
    linkLabel: "zoom.us/j/3456...",
    linkUrl: "https://zoom.us/j/3456",
  },
  {
    id: "automation-standup",
    timeLabel: "Tue Dec 8 · 2:00 PM",
    title: "Automation Stand-up",
    tag: "Automation",
    recurrence: "Every Tue",
    linkLabel: "zoom.us/j/4567...",
    linkUrl: "https://zoom.us/j/4567",
  },
];

export const TEAM_COLORS: Record<MeetingTeam, string> = {
  Robotics: "#8b5cf6",
  "Space Team": "#3b82f6",
  "UX Design": "#22c55e",
  Automation: "#f59e0b",
  "Front End": "#ef4444",
  IoT: "#94a3b8",
};

export const MOCK_MEETING_LIST: readonly MeetingListItem[] = [
  {
    id: "multi-modal-perception",
    timeLabel: "10:30",
    title: "Multi-Modal Perception",
    team: "Robotics",
    recurrence: "Every Fri",
    linkLabel: "zoom.us/j/1234...",
    startsAt: "2026-12-04T10:30",
    endsAt: "2026-12-04T11:00",
    extraCount: 3,
    action: "join",
  },
  {
    id: "ux-ui-design-weekly",
    timeLabel: "11:00",
    title: "UX/UI Design Meeting",
    team: "UX Design",
    recurrence: "Every Mon",
    linkLabel: "zoom.us/j/3456...",
    startsAt: "2026-12-04T11:00",
    endsAt: "2026-12-04T12:00",
    extraCount: 3,
    action: "remind",
  },
  {
    id: "space-team-sync",
    timeLabel: "12:00",
    title: "Space Team Sync",
    team: "Space Team",
    recurrence: "Every Fri",
    linkLabel: "zoom.us/j/2345...",
    startsAt: "2026-12-04T12:00",
    endsAt: "2026-12-04T13:00",
    extraCount: 3,
    action: "remind",
  },
  {
    id: "ux-ui-design-review",
    timeLabel: "11:00",
    title: "UX/UI Design Review",
    team: "UX Design",
    recurrence: "Every Mon",
    linkLabel: "zoom.us/j/3456...",
    startsAt: "2026-12-07T11:00",
    endsAt: "2026-12-07T12:00",
    extraCount: 3,
    action: "remind",
  },
  {
    id: "automation-standup",
    timeLabel: "2:00",
    title: "Automation Stand-up",
    team: "Automation",
    recurrence: "Every Tue",
    linkLabel: "zoom.us/j/4567...",
    startsAt: "2026-12-08T14:00",
    endsAt: "2026-12-08T14:30",
    extraCount: 3,
    action: "remind",
  },
  {
    id: "front-end-weekly",
    timeLabel: "3:00",
    title: "Front End Weekly",
    team: "Front End",
    recurrence: "Every Wed",
    linkLabel: "zoom.us/j/5678...",
    startsAt: "2026-12-09T15:00",
    endsAt: "2026-12-09T16:00",
    extraCount: 3,
    action: "remind",
  },
];

export const MOCK_MEETING_RECORDINGS: readonly MeetingRecordingItem[] = [
  {
    id: "rec-front-end",
    title: "Front End Weekly",
    host: "Hosted by Mohamed A.",
    team: "Front End",
    recordedAt: "2026-12-03T15:00",
    dateLabel: "Thu, Dec 3",
    durationLabel: "48:13",
    peopleCount: 6,
    summary:
      "Reviewed the new navigation and agreed to ship the sidebar update this sprint. Action items assigned to Dina and Ceren.",
  },
  {
    id: "rec-automation",
    title: "Automation Stand-up",
    host: "Hosted by Mohamed A.",
    team: "Automation",
    recordedAt: "2026-12-01T14:00",
    dateLabel: "Tue, Dec 1",
    durationLabel: "22:40",
    peopleCount: 5,
    summary: "Checked pipeline status and unblocked the sensor calibration task for the robotics team.",
  },
  {
    id: "rec-ux-review",
    title: "UX/UI Design Review",
    host: "Hosted by Mohamed A.",
    team: "UX Design",
    recordedAt: "2026-11-30T11:00",
    dateLabel: "Mon, Nov 30",
    durationLabel: "54:05",
    peopleCount: 7,
    summary: "Walked through last week's screens and collected notes for the meetings flow handoff.",
  },
  {
    id: "rec-multimodal",
    title: "Multi-Modal Perception",
    host: "Hosted by Mohamed A.",
    team: "Robotics",
    recordedAt: "2026-11-27T10:30",
    dateLabel: "Fri, Nov 27",
    durationLabel: "1:02:18",
    peopleCount: 8,
    summary: "Compared camera and lidar fusion results and agreed the next capture session.",
  },
  {
    id: "rec-space",
    title: "Space Team Sync",
    host: "Hosted by Mohamed A.",
    team: "Space Team",
    recordedAt: "2026-11-27T12:00",
    dateLabel: "Fri, Nov 27",
    durationLabel: "31:47",
    peopleCount: 4,
    summary: "Updated the mission timeline and confirmed the Friday review slot.",
  },
  {
    id: "rec-iot",
    title: "IoT Weekly Sync",
    host: "Hosted by Mohamed A.",
    team: "IoT",
    recordedAt: "2026-11-25T16:00",
    dateLabel: "Wed, Nov 25",
    durationLabel: "39:20",
    peopleCount: 5,
    summary: "Reviewed device telemetry and scheduled the firmware check for next week.",
  },
];

export function getMeetingListItem(meetingId: string): MeetingListItem | undefined {
  return MOCK_MEETING_LIST.find((meeting) => meeting.id === meetingId);
}

export function meetingJoinPath(meetingId: string): string {
  return `/meetings/${encodeURIComponent(meetingId)}/join`;
}

export function meetingRoomPath(meetingId: string): string {
  return `/meetings/${encodeURIComponent(meetingId)}`;
}
