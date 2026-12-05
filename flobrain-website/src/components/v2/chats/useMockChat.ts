"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { ChatAttachment, ChatMessage } from "./chatTypes";
import { mockAssistantReply } from "./mockChats";
import type { ChatSessionState } from "./useChatSession";

/** How long the mock "thinking" state lasts before the placeholder reply appears. */
export const MOCK_REPLY_DELAY_MS = 900;

type SendInput = {
  text: string;
  attachment?: ChatAttachment;
};

/**
 * Local message state for the screens the backend can't serve yet
 * (team room AI chat, document chat). Live chats use useChatSession.
 */
export function useMockChat(initialMessages: ChatMessage[] = []) {
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages);
  const [pending, setPending] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const counter = useRef(0);
  /** The user message still waiting for its mock reply. */
  const inFlight = useRef<{ id: string; text: string } | null>(null);

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    []
  );

  const send = useCallback(({ text, attachment }: SendInput) => {
    counter.current += 1;
    const id = `local-${counter.current}`;
    setMessages((current) => [
      ...current,
      { id: `${id}-user`, author: "user", sentAt: new Date().toISOString(), text, attachment },
    ]);
    inFlight.current = { id: `${id}-user`, text };
    setPending(true);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      setMessages((current) => [
        ...current,
        {
          id: `${id}-assistant`,
          author: "assistant",
          sentAt: new Date().toISOString(),
          content: mockAssistantReply(text, attachment?.name),
        },
      ]);
      setPending(false);
      timer.current = null;
      inFlight.current = null;
    }, MOCK_REPLY_DELAY_MS);
  }, []);

  /** Cancels the pending mock reply and takes the unanswered prompt back out of the thread. */
  const stop = useCallback((): string | null => {
    if (!timer.current) return null;
    clearTimeout(timer.current);
    timer.current = null;
    setPending(false);
    const unanswered = inFlight.current;
    inFlight.current = null;
    if (!unanswered) return null;
    setMessages((current) => current.filter((message) => message.id !== unanswered.id));
    return unanswered.text;
  }, []);

  return { messages, pending, send, stop };
}

/** Wraps the mock chat in the same shape as a live session, for screens with no API yet. */
export function useMockSession(initialMessages: ChatMessage[] = []): ChatSessionState {
  const { messages, pending, send, stop } = useMockChat(initialMessages);
  return {
    messages,
    pending,
    loading: false,
    loadError: null,
    sendError: null,
    send: (text) => send({ text }),
    retry: () => undefined,
    stop,
    takeFailedPrompt: () => null,
  };
}
