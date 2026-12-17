/**
 * Data for the pre-join screens (Join Preview and Meeting Still in Progress).
 * Times are local wall-clock ISO strings ("2026-12-04T11:00") so they never shift
 * with the viewer's time zone. Swap the mock for API data without touching the UI.
 */
import type { MeetingUpcoming } from "../meetingTypes";

export type MeetingHost = {
  id: string;
  name: string;
};

export type MeetingDetails = {
  id: string;
  title: string;
  /** Scheduled start, e.g. "2026-12-04T11:00". */
  startsAt: string;
  host: MeetingHost;
};

export type MeetingRecording = {
  id: string;
  title: string;
  /** Date the recording was made, e.g. "2026-12-03". */
  recordedOn: string;
  /** Length shown as mm:ss, e.g. "48:13". */
  durationLabel: string;
};

export type MediaDeviceKind = "microphone" | "speaker" | "camera";

export type MediaDeviceOption = {
  id: string;
  kind: MediaDeviceKind;
  label: string;
};

export type DevicePreferences = {
  microphoneId: string;
  speakerId: string;
  cameraId: string;
  /** Join muted. The bottom-bar microphone button shows the same setting. */
  muteMicrophoneOnJoin: boolean;
  /** Join with video off. The bottom-bar camera button shows the same setting. */
  turnOffVideoOnJoin: boolean;
};

/** The meeting currently using the room ("Now in this room"). */
export type CurrentRoomMeeting = {
  title: string;
  startedAt: string;
  scheduledEndAt: string;
};

export type WaitingParticipant = {
  id: string;
  name: string;
  initials: string;
  isYou?: boolean;
};

export type WaitingRoomInfo = {
  /** Clock the waiting room is measured against. Mock data pins it; the API sends server time. */
  now: string;
  /** Null when the room is free, so Join goes straight in. */
  currentMeeting: CurrentRoomMeeting | null;
  estimatedWaitMinutes: number;
  /** People waiting to join, current user first. */
  participants: readonly WaitingParticipant[];
  /** Everyone invited, for the "Waiting (3 of 5)" count. */
  invitedCount: number;
};

export type MeetingLobbyData = {
  meeting: MeetingDetails;
  currentUser: { id: string; name: string };
  upcomingCount: number;
  upcomingMeetings: readonly MeetingUpcoming[];
  recordings: readonly MeetingRecording[];
  devices: readonly MediaDeviceOption[];
  defaultPreferences: DevicePreferences;
  waitingRoom: WaitingRoomInfo;
};
