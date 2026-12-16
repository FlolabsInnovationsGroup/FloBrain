import type { MeetingRoomData, MeetingRoomState } from "./meetingTypes";

/** Static mock for the Meetings frames (active 798-1456, waiting 798-2041). */
export const MOCK_MEETING_ROOM: MeetingRoomData = {
  id: "ux-ui-design-weekly",
  title: "UX/UI Design Meeting",
  headerDateLabel: "Fri, Dec 4, 2026 | 11:00 AM",
  sidebarTitle: "UX/UI Design",
  sidebarDateLabel: "6/12/2026 11:00 A.M",
  scheduledTimeLabel: "11:00 AM",
  waitingStatusLabel: "Waiting to start",
  elapsedLabel: "24:01:45",
  speakerName: "Mohamed A.",
  participants: [
    { id: "emily-faulk", name: "Emily Faulk", muted: true },
    { id: "kendra-avery", name: "Kendra Avery", muted: true },
    { id: "dina-tarek", name: "Dina Tarek", muted: false },
    { id: "serina-zou", name: "Serina Zou", muted: true },
    { id: "ceren-genc", name: "Ceren Genc", muted: true },
  ],
  upcomingCount: 20,
  upcomingMeetings: [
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
  ],
  chatGroups: [
    {
      id: "chat-1101",
      timestampLabel: "11:01 AM",
      messages: [
        { id: "msg-1", sender: "Ceren Genc", text: "Good afternoon, everyone." },
        { id: "msg-2", text: "We will start this meeting" },
      ],
    },
    {
      id: "chat-1102",
      timestampLabel: "11:02 AM",
      messages: [{ id: "msg-3", sender: "Kendra Avery", text: "Yes, Let's start this meeting" }],
    },
    {
      id: "chat-1104",
      timestampLabel: "11:04 AM",
      messages: [
        {
          id: "msg-4",
          sender: "Ceren Genc",
          text: "Today, we are here to\ndiscuss last week's designs.",
        },
      ],
    },
  ],
};

export const DEFAULT_MEETING_STATE: MeetingRoomState = "active";
