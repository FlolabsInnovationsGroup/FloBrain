import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ChatScreen } from "./ChatScreen";
import type { ChatSessionState } from "./useChatSession";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

function session(overrides: Partial<ChatSessionState>): ChatSessionState {
  return {
    messages: [],
    loading: false,
    loadError: null,
    pending: false,
    sendError: null,
    send: vi.fn(),
    retry: vi.fn(),
    ...overrides,
  };
}

const userMessage = {
  id: "m1",
  author: "user" as const,
  sentAt: "2026-12-01T10:00:00Z",
  text: "How can I improve my website?",
};

describe("ChatScreen", () => {
  it("puts a failed prompt back in the text box on Edit prompt", () => {
    const takeFailedPrompt = vi.fn(() => "How can I improve my website?");
    render(
      <ChatScreen
        title="Chat"
        subtitle="Saved"
        session={session({
          messages: [userMessage],
          sendError: "Something went wrong. Try again.",
          takeFailedPrompt,
        })}
      />
    );
    expect(screen.getByLabelText("Message FloBrain")).toHaveValue("");
    fireEvent.click(screen.getByRole("button", { name: "Edit prompt" }));
    expect(takeFailedPrompt).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText("Message FloBrain")).toHaveValue("How can I improve my website?");
  });

  it("still offers Retry, and hides Edit prompt when the session can't give the prompt back", () => {
    const retry = vi.fn();
    render(
      <ChatScreen
        title="Chat"
        subtitle="Saved"
        session={session({ messages: [userMessage], sendError: "Failed", retry })}
      />
    );
    expect(screen.queryByRole("button", { name: "Edit prompt" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it("shows Stop while waiting and hands the prompt back when pressed", () => {
    const stop = vi.fn(() => "Plan my week");
    render(
      <ChatScreen
        title="Chat"
        subtitle="Saved"
        session={session({ messages: [userMessage], pending: true, stop })}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: "Stop generating" }));
    expect(stop).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText("Message FloBrain")).toHaveValue("Plan my week");
  });
});
