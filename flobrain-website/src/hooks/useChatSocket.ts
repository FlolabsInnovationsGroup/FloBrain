"use client";

/**
 * Live connection to one Flo-Chat room: ws(s)://<api>/ws/chat/<room>/?token=<access>.
 *
 * - Authenticates with the JWT access token in the query string (the only
 *   method chat/consumers.py supports). The URL is never logged.
 * - Sends {"type":"ping"} on open and every 30 s (keeps presence alive and
 *   opts in to presence.updated frames).
 * - Reconnects with exponential backoff + jitter. Close codes 4403 (removed /
 *   not a member) and 4404 (room deleted) are final. A failed handshake (the
 *   server rejects bad tokens / non-members before accepting, seen as 1006) or
 *   4401 triggers an authenticated REST call so apiClient refreshes the token;
 *   a 404 there means we are no longer a member.
 * - Merges incoming frames into the TanStack Query cache.
 * - Typing: sendTyping() sends {"type":"typing"} / {"type":"typing","active":false};
 *   incoming {"event":"typing"} frames (never our own; the server skips the
 *   sender) are listed in `typingUsers` until a stop, a message from that
 *   person, or CHAT_TYPING_EXPIRY_MS without a new event.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { getAccessToken } from "@/contexts/AuthContext";
import { apiErrorStatus } from "@/lib/api/common";
import {
  applyIncomingMessage,
  applyPresence,
  chatKeys,
  chatSocketUrl,
  fetchChatRoom,
  type ChatMessage,
  type ChatRoomDetail,
  type ChatRoomSummary,
} from "@/lib/api/chat";

export const CHAT_PING_INTERVAL_MS = 30_000;
export const CHAT_RECONNECT_BASE_MS = 1_000;
export const CHAT_RECONNECT_MAX_MS = 30_000;
const CLOSE_UNAUTHENTICATED = 4401;
const CLOSE_REMOVED = 4403;
const CLOSE_ROOM_DELETED = 4404;
const MAX_AUTH_RETRIES = 2;
/** Forget a typist after this long without a new typing event. */
export const CHAT_TYPING_EXPIRY_MS = 5_000;

export type ChatTypingUser = { id: string; name: string };

export type ChatSocketStatus =
  | "idle"
  | "connecting"
  | "open"
  | "reconnecting"
  | "unauthorized"
  | "removed"
  | "deleted";

type ServerFrame =
  | ({ event: "message.created" } & ChatMessage)
  | { event: "presence.updated"; room_id: number; user_id: string; online: boolean }
  | { event: "typing"; room_id: number; user_id: string; name: string; active: boolean }
  | { event: "pong" }
  | { event: "error"; error: string }
  | { event: "room.updated"; room_id: number; title: string }
  | { event: "room.deleted"; room_id: number }
  | { event: "member.added" | "member.removed" | "member.promoted"; room_id: number }
  | { event: "resource.added" | "resource.removed"; room_id: number };

export type UseChatSocketOptions = {
  roomId: number | null;
  enabled?: boolean;
  /** This user was removed from the room (or is not a member). */
  onRemoved?: () => void;
  /** The room was deleted. */
  onRoomDeleted?: () => void;
};

export type UseChatSocketResult = {
  status: ChatSocketStatus;
  /** Last error frame from the server (rejected message, rate limit...). */
  lastError: string | null;
  clearError: () => void;
  /** Sends a message over the socket; false when the socket is not open. */
  sendMessage: (content: string, attachmentIds?: number[]) => boolean;
  /** Tells the room we started (true) or stopped (false) typing; false when not open. */
  sendTyping: (active: boolean) => boolean;
  /** Other people typing right now, in the order they started. */
  typingUsers: ChatTypingUser[];
};

const NO_TYPISTS: ChatTypingUser[] = [];

export function reconnectDelay(attempt: number, random: () => number = Math.random): number {
  const exp = Math.min(CHAT_RECONNECT_MAX_MS, CHAT_RECONNECT_BASE_MS * 2 ** attempt);
  // Up to 25% jitter so many clients don't reconnect in lockstep.
  return Math.round(exp * (0.75 + random() * 0.25));
}

function parseFrame(raw: unknown): ServerFrame | null {
  if (typeof raw !== "string") return null;
  try {
    const data: unknown = JSON.parse(raw);
    if (data && typeof data === "object" && typeof (data as { event?: unknown }).event === "string") {
      return data as ServerFrame;
    }
  } catch {
    /* ignore malformed frames */
  }
  return null;
}

function applyFrame(queryClient: QueryClient, roomId: number, frame: ServerFrame): string | null {
  switch (frame.event) {
    case "message.created": {
      const { event: _event, ...message } = frame;
      void _event;
      applyIncomingMessage(queryClient, roomId, message);
      return null;
    }
    case "presence.updated":
      applyPresence(queryClient, roomId, frame.user_id, frame.online);
      return null;
    case "room.updated":
      queryClient.setQueryData<ChatRoomDetail>(chatKeys.room(roomId), (room) =>
        room ? { ...room, title: frame.title } : room
      );
      queryClient.setQueryData<ChatRoomSummary[]>(chatKeys.rooms(), (rooms) =>
        rooms?.map((room) => (room.id === roomId ? { ...room, title: frame.title } : room))
      );
      return null;
    case "member.added":
    case "member.removed":
    case "member.promoted":
      void queryClient.invalidateQueries({ queryKey: chatKeys.room(roomId) });
      void queryClient.invalidateQueries({ queryKey: chatKeys.rooms() });
      return null;
    case "resource.added":
    case "resource.removed":
      void queryClient.invalidateQueries({ queryKey: chatKeys.resources(roomId) });
      return null;
    case "error":
      return typeof frame.error === "string" ? frame.error : "Message rejected.";
    default:
      return null;
  }
}

export function useChatSocket({
  roomId,
  enabled = true,
  onRemoved,
  onRoomDeleted,
}: UseChatSocketOptions): UseChatSocketResult {
  const queryClient = useQueryClient();
  // State is tagged with the room it belongs to, so switching rooms never
  // shows the previous room's status or error.
  const [state, setState] = useState<{ room: number | null; status: ChatSocketStatus; error: string | null }>({
    room: null,
    status: "idle",
    error: null,
  });
  const [typing, setTyping] = useState<{ room: number | null; users: ChatTypingUser[] }>({ room: null, users: [] });
  const socketRef = useRef<WebSocket | null>(null);
  const removedRef = useRef(onRemoved);
  const deletedRef = useRef(onRoomDeleted);

  useEffect(() => {
    removedRef.current = onRemoved;
    deletedRef.current = onRoomDeleted;
  }, [onRemoved, onRoomDeleted]);

  useEffect(() => {
    if (roomId === null || !enabled || typeof WebSocket === "undefined") return;
    const room = roomId;
    const setStatus = (status: ChatSocketStatus) =>
      setState((current) => ({ room, status, error: current.room === room ? current.error : null }));
    const setLastError = (error: string) => setState((current) => ({ ...current, room, error }));
    const dropRoom = () => {
      queryClient.setQueryData<ChatRoomSummary[]>(chatKeys.rooms(), (rooms) => rooms?.filter((r) => r.id !== room));
      void queryClient.invalidateQueries({ queryKey: chatKeys.rooms() });
    };
    let disposed = false;
    let attempt = 0;
    let authRetries = 0;
    let everOpened = false;
    let pingTimer: ReturnType<typeof setInterval> | undefined;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    const typingTimers = new Map<string, ReturnType<typeof setTimeout>>();

    const stopTyping = (userId: string) => {
      const timer = typingTimers.get(userId);
      if (timer === undefined) return;
      clearTimeout(timer);
      typingTimers.delete(userId);
      setTyping((current) => ({ room, users: current.room === room ? current.users.filter((u) => u.id !== userId) : [] }));
    };
    const clearTyping = () => {
      for (const timer of typingTimers.values()) clearTimeout(timer);
      typingTimers.clear();
      setTyping({ room, users: [] });
    };
    const onTyping = (userId: string, name: string, active: boolean) => {
      if (!active) {
        stopTyping(userId);
        return;
      }
      const existing = typingTimers.get(userId);
      if (existing !== undefined) clearTimeout(existing);
      typingTimers.set(
        userId,
        setTimeout(() => stopTyping(userId), CHAT_TYPING_EXPIRY_MS)
      );
      setTyping((current) => {
        const users = current.room === room ? current.users : [];
        if (users.some((u) => u.id === userId && u.name === name)) return current;
        const index = users.findIndex((u) => u.id === userId);
        if (index >= 0) return { room, users: users.map((u, i) => (i === index ? { id: userId, name } : u)) };
        return { room, users: [...users, { id: userId, name }] };
      });
    };

    const stopPing = () => {
      if (pingTimer !== undefined) clearInterval(pingTimer);
      pingTimer = undefined;
    };

    const schedule = () => {
      if (disposed) return;
      setStatus("reconnecting");
      const delay = reconnectDelay(attempt);
      attempt += 1;
      retryTimer = setTimeout(connect, delay);
    };

    function connect() {
      if (disposed) return;
      const token = getAccessToken();
      if (!token) {
        setStatus("unauthorized");
        return;
      }
      setStatus(everOpened ? "reconnecting" : "connecting");
      let socket: WebSocket;
      try {
        socket = new WebSocket(`${chatSocketUrl(room)}?token=${encodeURIComponent(token)}`);
      } catch {
        schedule();
        return;
      }
      socketRef.current = socket;
      let opened = false;

      socket.onopen = () => {
        if (disposed) return;
        opened = true;
        const resync = everOpened;
        everOpened = true;
        attempt = 0;
        authRetries = 0;
        setStatus("open");
        socket.send(JSON.stringify({ type: "ping" }));
        stopPing();
        pingTimer = setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: "ping" }));
        }, CHAT_PING_INTERVAL_MS);
        if (resync) {
          // Catch up on anything sent while we were disconnected.
          void queryClient.invalidateQueries({ queryKey: chatKeys.messages(room) });
          void queryClient.invalidateQueries({ queryKey: chatKeys.room(room) });
          void queryClient.invalidateQueries({ queryKey: chatKeys.resources(room) });
        }
      };

      socket.onmessage = (event: MessageEvent) => {
        if (disposed) return;
        const frame = parseFrame(event.data);
        if (!frame) return;
        if (frame.event === "room.deleted") return; // the 4404 close follows
        if (frame.event === "typing") {
          if (typeof frame.user_id === "string" && frame.user_id) {
            const name = typeof frame.name === "string" && frame.name ? frame.name.slice(0, 100) : "Someone";
            onTyping(frame.user_id, name, frame.active !== false);
          }
          return;
        }
        if (frame.event === "message.created" && frame.sender_id) stopTyping(frame.sender_id);
        const error = applyFrame(queryClient, room, frame);
        if (error) setLastError(error);
      };

      socket.onclose = (event: CloseEvent) => {
        stopPing();
        if (!disposed) clearTyping();
        if (socketRef.current === socket) socketRef.current = null;
        if (disposed) return;
        if (event.code === CLOSE_REMOVED) {
          setStatus("removed");
          dropRoom();
          removedRef.current?.();
          return;
        }
        if (event.code === CLOSE_ROOM_DELETED) {
          setStatus("deleted");
          queryClient.removeQueries({ queryKey: chatKeys.room(room) });
          dropRoom();
          deletedRef.current?.();
          return;
        }
        // The consumer closes before accepting on a bad token or a
        // non-member, which browsers report as 1006 (HTTP 403), not 4401/4403.
        // So a socket that never opened is checked over REST: that refreshes
        // an expired access token (apiClient) and tells us if we're still a member.
        if (event.code === CLOSE_UNAUTHENTICATED || !opened) {
          if (authRetries >= MAX_AUTH_RETRIES) {
            authRetries = 0;
            schedule();
            return;
          }
          authRetries += 1;
          setStatus("reconnecting");
          fetchChatRoom(room)
            .then((detail) => {
              queryClient.setQueryData(chatKeys.room(room), detail);
              if (!disposed) {
                if (event.code === CLOSE_UNAUTHENTICATED) connect();
                else schedule();
              }
            })
            .catch((error: unknown) => {
              if (disposed) return;
              const status = apiErrorStatus(error);
              if (status === 404) {
                setStatus("removed");
                dropRoom();
                removedRef.current?.();
              } else if (status === 401) {
                setStatus("unauthorized");
              } else {
                schedule();
              }
            });
          return;
        }
        schedule();
      };
    }

    connect();

    return () => {
      disposed = true;
      stopPing();
      for (const timer of typingTimers.values()) clearTimeout(timer);
      typingTimers.clear();
      if (retryTimer !== undefined) clearTimeout(retryTimer);
      const socket = socketRef.current;
      socketRef.current = null;
      if (socket) {
        socket.onopen = null;
        socket.onmessage = null;
        socket.onclose = null;
        if (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING) {
          socket.close(1000);
        }
      }
    };
  }, [roomId, enabled, queryClient]);

  const sendMessage = useCallback((content: string, attachmentIds: number[] = []) => {
    const socket = socketRef.current;
    if (!socket || socket.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify({ content, attachment_ids: attachmentIds }));
    return true;
  }, []);

  const sendTyping = useCallback((active: boolean) => {
    const socket = socketRef.current;
    if (!socket || socket.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify(active ? { type: "typing" } : { type: "typing", active: false }));
    return true;
  }, []);

  const clearError = useCallback(() => setState((current) => ({ ...current, error: null })), []);

  const active = roomId !== null && enabled;
  const mine = active && state.room === roomId;
  return {
    status: !active ? "idle" : mine ? state.status : "connecting",
    lastError: mine ? state.error : null,
    clearError,
    sendMessage,
    sendTyping,
    typingUsers: active && typing.room === roomId ? typing.users : NO_TYPISTS,
  };
}
