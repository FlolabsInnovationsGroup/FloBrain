/**
 * Flo Meeting waiting-room endpoints: /api/meetings/<id>/waiting-room/.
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
