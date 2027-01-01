/**
 * Flo Meeting endpoints under /api/meetings/: details, device preferences,
 * upcoming list, recordings and the waiting room.
 * Shapes follow meetings/views.py.
 */

import { apiClient, getApiBaseUrl } from "../axios";

export type WaitingRoomParticipantApi = {
  id: string;
  name: string;
  initials: string;
  is_you: boolean;
};

export type CurrentRoomMeetingApi = {
  title: string;
  started_at: string;
  scheduled_end_at: string;
};

export type WaitingRoomApi = {
  server_time: string;
  current_meeting: CurrentRoomMeetingApi | null;
  estimated_wait_minutes: number;
  participants: WaitingRoomParticipantApi[];
  invited_count: number;
};

function waitingRoomPath(meetingId: string | number): string {
  return `/api/meetings/${encodeURIComponent(String(meetingId))}/waiting-room/`;
}

/** GET the current waiting-room state for one meeting occurrence. */
export async function fetchWaitingRoom(
  meetingId: string | number,
  at: string
): Promise<WaitingRoomApi> {
  const { data } = await apiClient.get<WaitingRoomApi>(waitingRoomPath(meetingId), {
    params: { at },
  });
  return data;
}

/** POST "I'm waiting": records/refreshes this user and returns the new state. */
export async function joinWaitingRoom(
  meetingId: string | number,
  at: string
): Promise<WaitingRoomApi | null> {
  const { data } = await apiClient.post<WaitingRoomApi | undefined>(
    waitingRoomPath(meetingId),
    undefined,
    { params: { at } }
  );
  return data ?? null;
}

/** DELETE waiting-room presence. */
export async function leaveWaitingRoom(meetingId: string | number, at: string): Promise<void> {
  await apiClient.delete(waitingRoomPath(meetingId), { params: { at } });
}

/** ws(s)://<api host>/ws/meetings/<id>/waiting-room/ (token added by the hook). */
export function waitingRoomSocketUrl(
  meetingId: string | number,
  at: string,
  baseUrl: string = getApiBaseUrl()
): string {
  const url = new URL(baseUrl);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  const prefix = url.pathname.replace(/\/$/, "");
  url.pathname = `${prefix}/ws/meetings/${encodeURIComponent(String(meetingId))}/waiting-room/`;
  url.searchParams.set("at", at);
  url.hash = "";
  return url.toString();
}

export type MeetingPersonApi = { id: string; name: string; avatar_url: string | null };

export type MeetingDetailApi = {
  id: string;
  title: string;
  starts_at: string;
  ends_at: string;
  timezone: string;
  host: MeetingPersonApi;
  my_role: "host" | "attendee" | "team_member";
  invited: (MeetingPersonApi & { response_status: string })[];
  server_time: string;
};

export type MeetingPreferencesApi = {
  /** Browser device ids; "" means the system default. */
  microphone_id: string;
  speaker_id: string;
  camera_id: string;
  mute_microphone_on_join: boolean;
  turn_off_video_on_join: boolean;
};

export type UpcomingMeetingOccurrenceApi = {
  id: string;
  occurrence_start: string;
  starts_at: string;
  title: string;
  team: { id: string; name: string; color: string } | null;
  recurrence: { rule: string | null; readable: string };
  join_url: string | null;
  is_live: boolean;
};

export type UpcomingMeetingsApi = {
  results: UpcomingMeetingOccurrenceApi[];
  total_count: number;
};

export type MeetingRecordingApi = {
  id: number | string;
  title: string;
  recorded_at: string;
  duration_seconds: number | null;
};

export const meetingKeys = {
  detail: (meetingId: string, at: string | null) => ["meetings", "detail", meetingId, at] as const,
  waitingRoom: (meetingId: string, at: string) =>
    ["meetings", "waiting-room", meetingId, at] as const,
  preferences: ["meetings", "preferences"] as const,
  upcoming: (limit: number) => ["meetings", "upcoming", limit] as const,
  recentRecordings: (limit: number) => ["meetings", "recordings", "recent", limit] as const,
};

/** GET one meeting. `at` picks the occurrence of a repeating meeting. */
export async function fetchMeetingDetail(
  meetingId: string,
  at: string | null
): Promise<MeetingDetailApi> {
  const { data } = await apiClient.get<MeetingDetailApi>(
    `/api/meetings/${encodeURIComponent(meetingId)}/`,
    { params: at ? { at } : undefined }
  );
  return data;
}

export async function fetchMeetingPreferences(): Promise<MeetingPreferencesApi> {
  const { data } = await apiClient.get<MeetingPreferencesApi>("/api/meetings/preferences/");
  return data;
}

/** PUT replaces everything: a field left out goes back to its default, so all are required. */
export async function saveMeetingPreferences(
  preferences: MeetingPreferencesApi
): Promise<MeetingPreferencesApi> {
  const { data } = await apiClient.put<MeetingPreferencesApi>(
    "/api/meetings/preferences/",
    preferences
  );
  return data;
}

export async function fetchUpcomingOccurrences(limit: number): Promise<UpcomingMeetingsApi> {
  const { data } = await apiClient.get<UpcomingMeetingsApi>("/api/meetings/upcoming/", {
    params: { limit },
  });
  return data;
}

/** Newest recordings from the last month. */
export async function fetchRecentRecordings(limit: number): Promise<MeetingRecordingApi[]> {
  const { data } = await apiClient.get<{ items: MeetingRecordingApi[] }>(
    "/api/meetings/recordings/",
    { params: { limit } }
  );
  return data.items;
}
