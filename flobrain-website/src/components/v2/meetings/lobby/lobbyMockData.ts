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

const LOBBIES: Record<string, MeetingLobbyData> = {
  [MOCK_MEETING_LOBBY.meeting.id]: MOCK_MEETING_LOBBY,
};

/** Mock lookup by meeting id. Returns undefined for unknown meetings. */
export function getMockMeetingLobby(meetingId: string): MeetingLobbyData | undefined {
  return LOBBIES[meetingId];
}
