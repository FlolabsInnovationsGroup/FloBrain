/**
 * Data for the pre-join screens (Join Preview and Meeting Still in Progress).
 * Built from the API by MeetingLobbyLoader.
 */
import type { MeetingUpcoming } from "../meetingTypes";

export type MeetingHost = {
  id: string;
  name: string;
};

export type MeetingDetails = {
  id: string;
  title: string;
  /** Scheduled start with its offset, e.g. "2026-12-04T11:00:00+00:00". */
  startsAt: string;
  host: MeetingHost;
};

export type MeetingRecording = {
  id: string;
  title: string;
  /** When the recording was made. */
  recordedOn: string;
  /** Length shown as mm:ss, e.g. "48:13". */
  durationLabel: string;
};

export type MediaDeviceKind = "microphone" | "speaker" | "camera";

export type MediaDeviceOption = {
  /** Browser device id; "" is the system default. */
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
  /** Server time the waiting room is measured against. */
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
  /** From the address; null when the link doesn't say which session. */
  at: string | null;
  /** Empty while the profile loads. */
  currentUserName: string;
  upcomingCount: number;
  upcomingMeetings: readonly MeetingUpcoming[];
  recordings: readonly MeetingRecording[];
  defaultPreferences: DevicePreferences;
  waitingRoom: WaitingRoomInfo;
};
