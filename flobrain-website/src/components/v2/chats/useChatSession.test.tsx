import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createChat, fetchChat, sendChatMessage } from "@/lib/v2-api";
import {
  apiMessageToChatMessage,
  chatErrorMessage,
  chatTitleFrom,
  useChatSession,
} from "./useChatSession";

vi.mock("@/lib/v2-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/v2-api")>()),
  createChat: vi.fn(),
  fetchChat: vi.fn(),
  sendChatMessage: vi.fn(),
}));

const reply = {
  id: 7,
  title: "Plan my week",
  timestamp: "2026-11-30T10:00:00Z",
  messages: [
    { id: 1, role: "user", type: "user", text: "Plan my week", timestamp: "2026-11-30T10:00:00Z" },
    {
      id: 2,
      role: "assistant",
      type: "assistant",
      text: "**Monday**",
      timestamp: "2026-11-30T10:00:01Z",
    },
  ],
};

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

function httpError(status?: number) {
  const error = new AxiosError("fail");
  if (status) {
    error.response = {
      status,
      data: {},
      statusText: "",
      headers: {},
      config: { headers: new AxiosHeaders() },
    };
  }
  return error;
}

describe("chat helpers", () => {
  it("builds a short title from the first line", () => {
    expect(chatTitleFrom("  Hello\nmore")).toBe("Hello");
    expect(chatTitleFrom("")).toBe("New chat");
    expect(chatTitleFrom("x".repeat(80))).toHaveLength(60);
  });

  it("maps API messages to thread messages", () => {
    expect(apiMessageToChatMessage(reply.messages[0] as never)).toMatchObject({
      author: "user",
      text: "Plan my week",
    });
    expect(apiMessageToChatMessage(reply.messages[1] as never)).toMatchObject({
      author: "assistant",
      markdown: "**Monday**",
    });
  });

  it("explains common errors in plain words", () => {
    expect(chatErrorMessage(httpError(401))).toMatch(/Sign in/);
    expect(chatErrorMessage(httpError(429))).toMatch(/usage limit/);
    expect(chatErrorMessage(httpError())).toMatch(/Can't reach/);
    expect(chatErrorMessage(new Error("x"))).toBe("Something went wrong. Try again.");
  });
});

describe("useChatSession", () => {
  const push = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useRouter).mockReturnValue({ push } as unknown as ReturnType<typeof useRouter>);
  });

  it("creates a chat on the first send, then opens it", async () => {
    vi.mocked(createChat).mockResolvedValue({ ...reply, messages: [] } as never);
    vi.mocked(sendChatMessage).mockResolvedValue(reply as never);
    const { result } = renderHook(() => useChatSession(), { wrapper });

    act(() => result.current.send("Plan my week"));
    expect(result.current.messages.at(-1)).toMatchObject({ author: "user", text: "Plan my week" });

    await waitFor(() => expect(push).toHaveBeenCalledWith("/chats/7"));
    expect(createChat).toHaveBeenCalledWith("Plan my week");
    expect(sendChatMessage).toHaveBeenCalledWith(7, "Plan my week", expect.any(AbortSignal));
  });

  it("keeps the text after a failed send and retries without a second chat", async () => {
    vi.mocked(createChat).mockResolvedValue({ ...reply, messages: [] } as never);
    vi.mocked(sendChatMessage)
      .mockRejectedValueOnce(httpError(500))
      .mockResolvedValue(reply as never);
    const { result } = renderHook(() => useChatSession(), { wrapper });

    act(() => result.current.send("Plan my week"));
    await waitFor(() => expect(result.current.sendError).toBe("Something went wrong. Try again."));
    expect(result.current.messages.at(-1)).toMatchObject({ text: "Plan my week" });

    act(() => result.current.retry());
    await waitFor(() => expect(push).toHaveBeenCalledWith("/chats/7"));
    expect(createChat).toHaveBeenCalledTimes(1);
  });

  it("hands back a failed prompt for editing and clears the error", async () => {
    vi.mocked(fetchChat).mockResolvedValue({ ...reply, messages: [] } as never);
    vi.mocked(sendChatMessage).mockRejectedValue(httpError(500));
    const { result } = renderHook(() => useChatSession(7), { wrapper });

    act(() => result.current.send("Plan my week"));
    await waitFor(() => expect(result.current.sendError).not.toBeNull());

    let text: string | null | undefined;
    act(() => {
      text = result.current.takeFailedPrompt?.();
    });
    expect(text).toBe("Plan my week");
    await waitFor(() => expect(result.current.sendError).toBeNull());
    expect(result.current.messages).toHaveLength(0);
  });

  it("stops waiting for a reply, aborts the request and hands the prompt back", async () => {
    vi.mocked(fetchChat).mockResolvedValue({ ...reply, messages: [] } as never);
    let signal: AbortSignal | undefined;
    vi.mocked(sendChatMessage).mockImplementation(
      (_id, _text, s) =>
        new Promise((_resolve, reject) => {
          signal = s;
          s?.addEventListener("abort", () => reject(new Error("canceled")));
        })
    );
    const { result } = renderHook(() => useChatSession(7), { wrapper });

    act(() => result.current.send("Plan my week"));
    await waitFor(() => expect(signal).toBeDefined());
    expect(result.current.pending).toBe(true);

    let text: string | null | undefined;
    act(() => {
      text = result.current.stop?.();
    });
    expect(text).toBe("Plan my week");
    expect(signal?.aborted).toBe(true);
    await waitFor(() => expect(result.current.pending).toBe(false));
    expect(result.current.sendError).toBeNull();
    expect(result.current.messages).toHaveLength(0);
    expect(push).not.toHaveBeenCalled();
  });

  it("has nothing to stop or edit when idle", () => {
    const { result } = renderHook(() => useChatSession(), { wrapper });
    expect(result.current.stop?.()).toBeNull();
    expect(result.current.takeFailedPrompt?.()).toBeNull();
  });

  it("loads a saved chat and its title", async () => {
    vi.mocked(fetchChat).mockResolvedValue(reply as never);
    const { result } = renderHook(() => useChatSession(7), { wrapper });
    await waitFor(() => expect(result.current.messages).toHaveLength(2));
    expect(result.current.title).toBe("Plan my week");
    expect(fetchChat).toHaveBeenCalledWith(7);
  });
});
