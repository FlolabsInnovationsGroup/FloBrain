"use client";

import { useCallback, useEffect, useState } from "react";

import type { WaitingRoomInfo } from "@/components/v2/meetings/lobby/lobbyTypes";
import { getAccessToken } from "@/contexts/AuthContext";
import {
  fetchWaitingRoom,
  joinWaitingRoom,
  leaveWaitingRoom,
  waitingRoomSocketUrl,
  type WaitingRoomApi,
} from "@/lib/api/meetings";

/** Presence in the cache expires after 60 s; refresh well before that. */
export const WAITING_ROOM_HEARTBEAT_MS = 20_000;
export const WAITING_ROOM_RECONNECT_BASE_MS = 1_000;
export const WAITING_ROOM_RECONNECT_MAX_MS = 30_000;

type ServerFrame = ({ event: "waiting_room.updated" } & WaitingRoomApi) | { event: "pong" };

export function mapWaitingRoom(api: WaitingRoomApi): WaitingRoomInfo {
  const participants = api.participants.map((person) => ({
    id: person.id,
    name: person.name,
    initials: person.initials,
    isYou: person.is_you,
  }));
  const me = participants.find((person) => person.isYou);

  return {
    now: api.server_time,
    currentMeeting: api.current_meeting
      ? {
          title: api.current_meeting.title,
          startedAt: api.current_meeting.started_at,
          scheduledEndAt: api.current_meeting.scheduled_end_at,
        }
      : null,
    estimatedWaitMinutes: api.estimated_wait_minutes,
    participants: me ? [me, ...participants.filter((person) => person !== me)] : participants,
    invitedCount: api.invited_count,
  };
}

export function waitingRoomReconnectDelay(
  attempt: number,
  random: () => number = Math.random
): number {
  const exp = Math.min(
    WAITING_ROOM_RECONNECT_MAX_MS,
    WAITING_ROOM_RECONNECT_BASE_MS * 2 ** attempt
  );
  return Math.round(exp * (0.75 + random() * 0.25));
}

function parseFrame(raw: unknown): ServerFrame | null {
  if (typeof raw !== "string") return null;
  try {
    const data: unknown = JSON.parse(raw);
    if (
      data &&
      typeof data === "object" &&
      typeof (data as { event?: unknown }).event === "string"
    ) {
      return data as ServerFrame;
    }
  } catch {
    /* ignore malformed frames */
  }
  return null;
}

function isWaitingRoomApi(value: unknown): value is WaitingRoomApi {
  if (!value || typeof value !== "object") return false;
  const data = value as Partial<WaitingRoomApi>;
  return (
    typeof data.server_time === "string" &&
    Array.isArray(data.participants) &&
    typeof data.invited_count === "number"
  );
}

export type UseWaitingRoomOptions = {
  meetingId: string;
  occurrenceStart: string;
  /** Fallback shown until the API answers (also used by the mock screens). */
  initial: WaitingRoomInfo;
  /** Only numeric ids exist on the backend; legacy mock slugs stay local. */
  enabled: boolean;
};

export function useWaitingRoom({
  meetingId,
  occurrenceStart,
  initial,
  enabled,
}: UseWaitingRoomOptions) {
  const [waitingRoom, setWaitingRoom] = useState<WaitingRoomInfo>(initial);

  useEffect(() => {
    if (!enabled || !meetingId || !occurrenceStart) return;

    let disposed = false;
    let socket: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let attempt = 0;

    const apply = (api: WaitingRoomApi | null | undefined) => {
      if (!disposed && isWaitingRoomApi(api)) {
        setWaitingRoom(mapWaitingRoom(api));
      }
    };

    const refresh = () => {
      joinWaitingRoom(meetingId, occurrenceStart)
        .then(apply)
        .catch(() => {
          /* keep the last known state; the next heartbeat retries */
        });
    };

    void fetchWaitingRoom(meetingId, occurrenceStart)
      .then(apply)
      .catch(() => {});
    refresh();
    const heartbeatTimer = setInterval(refresh, WAITING_ROOM_HEARTBEAT_MS);

    const connect = () => {
      if (disposed || typeof WebSocket === "undefined") return;
      const token = getAccessToken();
      if (!token) return;

      let current: WebSocket;
      try {
        current = new WebSocket(
          `${waitingRoomSocketUrl(meetingId, occurrenceStart)}&token=${encodeURIComponent(token)}`
        );
      } catch {
        scheduleReconnect();
        return;
      }
      socket = current;

      current.onopen = () => {
        if (disposed) return;
        attempt = 0;
      };
      current.onmessage = (event: MessageEvent) => {
        if (disposed) return;
        const frame = parseFrame(event.data);
        if (!frame) return;
        if (frame.event === "waiting_room.updated") {
          apply(frame);
        }
      };
      current.onclose = () => {
        if (socket === current) socket = null;
        if (!disposed) scheduleReconnect();
      };
      current.onerror = () => {
        /* onclose fires next */
      };
    };

    const scheduleReconnect = () => {
      if (disposed) return;
      const delay = waitingRoomReconnectDelay(attempt);
      attempt += 1;
      retryTimer = setTimeout(connect, delay);
    };

    connect();

    return () => {
      disposed = true;
      clearInterval(heartbeatTimer);
      if (retryTimer !== undefined) clearTimeout(retryTimer);
      if (socket) {
        socket.onopen = null;
        socket.onmessage = null;
        socket.onclose = null;
        socket.onerror = null;
        if (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING) {
          socket.close(1000);
        }
        socket = null;
      }
    };
  }, [enabled, meetingId, occurrenceStart]);

  const leave = useCallback(async () => {
    if (!enabled || !meetingId || !occurrenceStart) return;
    try {
      await leaveWaitingRoom(meetingId, occurrenceStart);
    } catch {
      /* presence also expires on its own after 60 s */
    }
  }, [enabled, meetingId, occurrenceStart]);

  return { waitingRoom, leave };
}
