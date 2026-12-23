// Mock data for the Join Preview and Meeting Still in Progress screens.
// TODO(api): replace with the meeting, recordings and waiting-room endpoints.
import { MOCK_MEETING_ROOM } from "../meetingMockData";
import type { MeetingLobbyData } from "./lobbyTypes";

export const MOCK_MEETING_LOBBY: MeetingLobbyData = {
  meeting: {
    id: MOCK_MEETING_ROOM.id,
    title: "UX/UI Design Meeting",
    startsAt: "2026-12-04T11:00",
    host: { id: "mohamed-a", name: "Mohamed A." },
  },
  currentUser: { id: "kendra-avery", name: "Kendra Avery" },
  upcomingCount: MOCK_MEETING_ROOM.upcomingCount,
  upcomingMeetings: MOCK_MEETING_ROOM.upcomingMeetings,
  recordings: [
    { id: "rec-front-end", title: "Front End Weekly", recordedOn: "2026-12-03", durationLabel: "48:13" },
    { id: "rec-automation", title: "Automation Stand-up", recordedOn: "2026-12-01", durationLabel: "22:40" },
    { id: "rec-ux-review", title: "UX/UI Design Review", recordedOn: "2026-11-30", durationLabel: "54:05" },
  ],
  devices: [
    { id: "mic-default", kind: "microphone", label: "Default - MacBook Pro Microphone" },
    { id: "mic-airpods", kind: "microphone", label: "AirPods Pro" },
    { id: "mic-usb", kind: "microphone", label: "USB Audio Microphone" },
    { id: "spk-default", kind: "speaker", label: "Default - MacBook Pro Speakers" },
    { id: "spk-airpods", kind: "speaker", label: "AirPods Pro" },
    { id: "spk-display", kind: "speaker", label: "Studio Display Speakers" },
    { id: "cam-facetime", kind: "camera", label: "FaceTime HD Camera" },
    { id: "cam-display", kind: "camera", label: "Studio Display Camera" },
  ],
  defaultPreferences: {
    microphoneId: "mic-default",
    speakerId: "spk-default",
    cameraId: "cam-facetime",
    muteMicrophoneOnJoin: false,
    turnOffVideoOnJoin: false,
  },
  waitingRoom: {
    now: "2026-12-04T11:06",
    currentMeeting: {
      title: "Multi-Modal Perception",
      startedAt: "2026-12-04T10:30",
      scheduledEndAt: "2026-12-04T11:00",
    },
    estimatedWaitMinutes: 5,
    participants: [
      { id: "kendra-avery", name: "Kendra Avery", initials: "KA", isYou: true },
      { id: "dina-tarek", name: "Dina Tarek", initials: "DT" },
      { id: "serina-zou", name: "Serina Zou", initials: "SZ" },
    ],
    invitedCount: 5,
  },
};

const LOBBY_MEETINGS: Record<string, { title: string; startsAt: string }> = {
  [MOCK_MEETING_LOBBY.meeting.id]: {
    title: MOCK_MEETING_LOBBY.meeting.title,
    startsAt: MOCK_MEETING_LOBBY.meeting.startsAt,
  },
  "multi-modal-perception": { title: "Multi-Modal Perception", startsAt: "2026-12-04T10:30" },
  "space-team-sync": { title: "Space Team Sync", startsAt: "2026-12-04T12:00" },
  "ux-ui-design-review": { title: "UX/UI Design Review", startsAt: "2026-12-07T11:00" },
  "automation-standup": { title: "Automation Stand-up", startsAt: "2026-12-08T14:00" },
  "front-end-weekly": { title: "Front End Weekly", startsAt: "2026-12-09T15:00" },
};

/** Mock lookup by meeting id. Returns undefined for unknown meetings. */
export function getMockMeetingLobby(meetingId: string): MeetingLobbyData | undefined {
  const meeting = LOBBY_MEETINGS[meetingId];
  if (!meeting) return undefined;
  if (meetingId === MOCK_MEETING_LOBBY.meeting.id) return MOCK_MEETING_LOBBY;
  return {
    ...MOCK_MEETING_LOBBY,
    meeting: {
      ...MOCK_MEETING_LOBBY.meeting,
      id: meetingId,
      title: meeting.title,
      startsAt: meeting.startsAt,
    },
    waitingRoom: {
      ...MOCK_MEETING_LOBBY.waitingRoom,
      currentMeeting: meetingId === "multi-modal-perception" ? null : MOCK_MEETING_LOBBY.waitingRoom.currentMeeting,
    },
  };
}
