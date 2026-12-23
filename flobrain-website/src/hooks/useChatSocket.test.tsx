import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { fetchChatRoom } = vi.hoisted(() => ({ fetchChatRoom: vi.fn() }));

vi.mock("@/contexts/AuthContext", () => ({ getAccessToken: () => "tok en" }));
vi.mock("@/lib/axios", () => ({
  apiClient: {},
  getApiBaseUrl: () => "http://localhost:8000",
}));
vi.mock("@/lib/api/chat", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/chat")>();
  return { ...actual, fetchChatRoom };
});

import { chatKeys, flattenMessages, type ChatMessagesData } from "@/lib/api/chat";
import { CHAT_PING_INTERVAL_MS, CHAT_TYPING_EXPIRY_MS, reconnectDelay, useChatSocket } from "./useChatSocket";

class FakeSocket {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;
  static instances: FakeSocket[] = [];
  readyState = FakeSocket.CONNECTING;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: unknown }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  closedWith: number | null = null;
  constructor(public url: string) {
    FakeSocket.instances.push(this);
  }
  send(data: string) {
    this.sent.push(data);
  }
  close(code: number) {
    this.closedWith = code;
    this.readyState = FakeSocket.CLOSED;
  }
  open() {
    this.readyState = FakeSocket.OPEN;
    this.onopen?.();
  }
  receive(frame: unknown) {
    this.onmessage?.({ data: JSON.stringify(frame) });
  }
  serverClose(code: number) {
    this.readyState = FakeSocket.CLOSED;
    this.onclose?.({ code });
  }
}

function setup(roomId: number | null = 5, extra: { onRemoved?: () => void; onRoomDeleted?: () => void } = {}) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  const hook = renderHook(({ id }) => useChatSocket({ roomId: id, ...extra }), {
    wrapper,
    initialProps: { id: roomId },
  });
  return { queryClient, hook };
}

const last = () => FakeSocket.instances[FakeSocket.instances.length - 1];

beforeEach(() => {
  vi.useFakeTimers();
  FakeSocket.instances = [];
  vi.stubGlobal("WebSocket", FakeSocket);
  fetchChatRoom.mockReset();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("useChatSocket", () => {
  it("connects with the token in the query string and pings on open and every 30s", () => {
    const { hook } = setup();
    expect(last().url).toBe("ws://localhost:8000/ws/chat/5/?token=tok%20en");
    expect(hook.result.current.status).toBe("connecting");
    act(() => last().open());
    expect(hook.result.current.status).toBe("open");
    expect(last().sent).toEqual([JSON.stringify({ type: "ping" })]);
    act(() => vi.advanceTimersByTime(CHAT_PING_INTERVAL_MS));
    expect(last().sent).toHaveLength(2);
  });

  it("does nothing without a room", () => {
    const { hook } = setup(null);
    expect(FakeSocket.instances).toHaveLength(0);
    expect(hook.result.current.status).toBe("idle");
  });

  it("merges message.created frames into the messages cache", () => {
    const { hook, queryClient } = setup();
    const initial: ChatMessagesData = {
      pages: [{ results: [], has_more: false, next_before: null }],
      pageParams: [null],
    };
    queryClient.setQueryData(chatKeys.messages(5), initial);
    act(() => last().open());
    act(() =>
      last().receive({
        event: "message.created",
        id: 11,
        sender_id: "u2",
        sender_name: "Bo",
        sender_initials: "BO",
        sender_type: "user",
        content: "hi",
        attachments: [],
        created_at: "2026-12-18T09:00:00Z",
      })
    );
    const messages = flattenMessages(queryClient.getQueryData(chatKeys.messages(5)));
    expect(messages.map((m) => m.id)).toEqual([11]);
    expect(messages[0]).not.toHaveProperty("event");
    expect(hook.result.current.lastError).toBeNull();
  });

  it("surfaces error frames", () => {
    const { hook } = setup();
    act(() => last().open());
    act(() => last().receive({ event: "error", error: "You are sending messages too fast. Slow down." }));
    expect(hook.result.current.lastError).toMatch(/too fast/);
    act(() => hook.result.current.clearError());
    expect(hook.result.current.lastError).toBeNull();
  });

  it("sends messages only while open", () => {
    const { hook } = setup();
    expect(hook.result.current.sendMessage("x")).toBe(false);
    act(() => last().open());
    expect(hook.result.current.sendMessage("hello", [3])).toBe(true);
    expect(last().sent.at(-1)).toBe(JSON.stringify({ content: "hello", attachment_ids: [3] }));
  });

  it("reconnects with backoff after an unexpected close and resyncs", () => {
    const { hook, queryClient } = setup();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");
    act(() => last().open());
    act(() => last().serverClose(1006));
    expect(hook.result.current.status).toBe("reconnecting");
    expect(FakeSocket.instances).toHaveLength(1);
    act(() => vi.advanceTimersByTime(reconnectDelay(0, () => 1)));
    expect(FakeSocket.instances).toHaveLength(2);
    act(() => last().open());
    expect(invalidate).toHaveBeenCalledWith({ queryKey: chatKeys.messages(5) });
  });

  it("does not reconnect when removed from the room", () => {
    const onRemoved = vi.fn();
    const { hook } = setup(5, { onRemoved });
    act(() => last().open());
    act(() => last().serverClose(4403));
    act(() => vi.advanceTimersByTime(60_000));
    expect(FakeSocket.instances).toHaveLength(1);
    expect(hook.result.current.status).toBe("removed");
    expect(onRemoved).toHaveBeenCalledOnce();
  });

  it("reports a deleted room", () => {
    const onRoomDeleted = vi.fn();
    const { hook } = setup(5, { onRoomDeleted });
    act(() => last().serverClose(4404));
    expect(hook.result.current.status).toBe("deleted");
    expect(onRoomDeleted).toHaveBeenCalledOnce();
  });

  it("refreshes auth through REST on 4401 and reconnects", async () => {
    fetchChatRoom.mockResolvedValue({ id: 5 });
    setup();
    await act(async () => {
      last().serverClose(4401);
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(fetchChatRoom).toHaveBeenCalledWith(5);
    expect(FakeSocket.instances).toHaveLength(2);
  });

  it("checks membership over REST when the handshake is rejected (bad token / not a member)", async () => {
    const headers = new AxiosHeaders();
    fetchChatRoom.mockRejectedValue(
      new AxiosError("nf", "ERR", { headers }, null, { status: 404, statusText: "", headers: {}, config: { headers }, data: {} })
    );
    const onRemoved = vi.fn();
    const { hook } = setup(5, { onRemoved });
    await act(async () => {
      last().serverClose(1006);
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(fetchChatRoom).toHaveBeenCalledWith(5);
    expect(hook.result.current.status).toBe("removed");
    expect(onRemoved).toHaveBeenCalledOnce();
    act(() => vi.advanceTimersByTime(60_000));
    expect(FakeSocket.instances).toHaveLength(1);
  });

  it("retries with backoff after a rejected handshake when REST still works", async () => {
    fetchChatRoom.mockResolvedValue({ id: 5 });
    setup();
    await act(async () => {
      last().serverClose(1006);
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(FakeSocket.instances).toHaveLength(1);
    act(() => vi.advanceTimersByTime(reconnectDelay(0, () => 1)));
    expect(FakeSocket.instances).toHaveLength(2);
  });

  it("closes the socket and stops timers on unmount and room change", () => {
    const { hook } = setup();
    const first = last();
    act(() => first.open());
    hook.rerender({ id: 6 });
    expect(first.closedWith).toBe(1000);
    expect(last().url).toContain("/ws/chat/6/");
    const second = last();
    act(() => second.open());
    hook.unmount();
    expect(second.closedWith).toBe(1000);
    const sent = second.sent.length;
    act(() => vi.advanceTimersByTime(CHAT_PING_INTERVAL_MS * 3));
    expect(second.sent).toHaveLength(sent);
    expect(FakeSocket.instances).toHaveLength(2);
  });

  it("caps backoff at 30s", () => {
    expect(reconnectDelay(0, () => 1)).toBe(1000);
    expect(reconnectDelay(3, () => 1)).toBe(8000);
    expect(reconnectDelay(20, () => 1)).toBe(30000);
    expect(reconnectDelay(20, () => 0)).toBe(22500);
  });

  describe("typing", () => {
    const typing = (user: string, name: string, active = true) => ({
      event: "typing",
      room_id: 5,
      user_id: user,
      name,
      active,
    });

    it("sends typing start/stop frames only while open", () => {
      const { hook } = setup();
      expect(hook.result.current.sendTyping(true)).toBe(false);
      act(() => last().open());
      expect(hook.result.current.sendTyping(true)).toBe(true);
      expect(hook.result.current.sendTyping(false)).toBe(true);
      expect(last().sent.slice(1)).toEqual([
        JSON.stringify({ type: "typing" }),
        JSON.stringify({ type: "typing", active: false }),
      ]);
    });

    it("lists typists, refreshes their expiry and drops them after it", () => {
      const { hook } = setup();
      act(() => last().open());
      act(() => last().receive(typing("u1", "Ana")));
      act(() => last().receive(typing("u2", "Ben")));
      expect(hook.result.current.typingUsers).toEqual([
        { id: "u1", name: "Ana" },
        { id: "u2", name: "Ben" },
      ]);
      act(() => vi.advanceTimersByTime(CHAT_TYPING_EXPIRY_MS - 1000));
      act(() => last().receive(typing("u1", "Ana")));
      act(() => vi.advanceTimersByTime(1000));
      expect(hook.result.current.typingUsers).toEqual([{ id: "u1", name: "Ana" }]);
      act(() => vi.advanceTimersByTime(CHAT_TYPING_EXPIRY_MS));
      expect(hook.result.current.typingUsers).toEqual([]);
    });

    it("clears a typist on stop or when their message arrives", () => {
      const { hook } = setup();
      act(() => last().open());
      act(() => last().receive(typing("u1", "Ana")));
      act(() => last().receive(typing("u2", "Ben")));
      act(() => last().receive(typing("u1", "Ana", false)));
      expect(hook.result.current.typingUsers).toEqual([{ id: "u2", name: "Ben" }]);
      act(() =>
        last().receive({
          event: "message.created",
          id: 1,
          sender_id: "u2",
          sender_name: "Ben",
          sender_initials: "BE",
          sender_type: "user",
          content: "hi",
          attachments: [],
          created_at: "2026-12-18T09:00:00Z",
        })
      );
      expect(hook.result.current.typingUsers).toEqual([]);
    });

    it("ignores malformed typing frames and resets on disconnect or room change", () => {
      const { hook } = setup();
      act(() => last().open());
      act(() => last().receive({ event: "typing", name: "No id" }));
      expect(hook.result.current.typingUsers).toEqual([]);
      act(() => last().receive(typing("u1", "Ana")));
      act(() => last().serverClose(1011));
      expect(hook.result.current.typingUsers).toEqual([]);
      act(() => vi.advanceTimersByTime(reconnectDelay(0, () => 1)));
      act(() => last().open());
      act(() => last().receive(typing("u1", "Ana")));
      hook.rerender({ id: 6 });
      expect(hook.result.current.typingUsers).toEqual([]);
    });
  });
});
