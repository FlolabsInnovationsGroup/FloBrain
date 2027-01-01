/**
 * LiveKit call access: POST /api/livekit/token/ (livekit_integration/views.py).
 * The token is a credential. Keep it in memory only: never in a page URL,
 * storage or logs.
 */

import { apiClient } from "../axios";

export type LiveKitCredentials = {
  /** Valid for 15 minutes, for this one room. */
  token: string;
  /** LiveKit server address. Always use this one; it is never hard-coded. */
  url: string;
  room: string;
};

export async function fetchLiveKitToken(meetingId: string): Promise<LiveKitCredentials> {
  const { data } = await apiClient.post<LiveKitCredentials>("/api/livekit/token/", {
    calendar_event_id: Number(meetingId),
  });
  return data;
}
