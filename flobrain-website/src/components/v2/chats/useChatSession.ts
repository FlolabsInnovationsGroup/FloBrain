"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import type { BrainChatDetailApi, BrainMessageApi } from "@/lib/api";
import { createChat, fetchChat, sendChatMessage, v2Keys } from "@/lib/v2-api";
import type { ChatMessage } from "./chatTypes";

/** What a chat screen needs, whether the chat is live or mock. */
export type ChatSessionState = {
  messages: ChatMessage[];
  /** Saved chat title, when the chat has one. */
  title?: string;
  /** True while the saved chat is loading. */
  loading: boolean;
  /** Set when the saved chat could not be loaded. */
  loadError: string | null;
  /** True while waiting for the AI reply. */
  pending: boolean;
  /** Set when the last send failed; `retry` sends the same text again. */
  sendError: string | null;
  send: (text: string) => void;
  retry: () => void;
  /**
   * Stops waiting for the reply. Returns the prompt that was in flight so the
   * composer can show it again, or null when nothing was pending.
   */
  stop?: () => string | null;
  /** Clears a failed send and returns its prompt, for "Edit prompt". */
  takeFailedPrompt?: () => string | null;
};

const TITLE_LENGTH = 60;

export function chatTitleFrom(text: string): string {
  const line = text.trim().split("\n")[0] ?? "";
  return line.length > TITLE_LENGTH ? `${line.slice(0, TITLE_LENGTH - 1)}…` : line || "New chat";
}

export function apiMessageToChatMessage(message: BrainMessageApi): ChatMessage {
  const author = (message.type ?? message.role) === "user" ? "user" : "assistant";
  const sentAt = message.timestamp ?? new Date().toISOString();
  if (author === "user") {
    return { id: message.id, author, sentAt, text: message.text ?? "" };
  }
  return { id: message.id, author, sentAt, markdown: message.text ?? "" };
}

export function chatErrorMessage(error: unknown): string {
  if (isAxiosError(error)) {
    const status = error.response?.status;
    if (status === 401 || status === 403) return "Sign in to chat with FloBrain.";
    if (status === 404) return "This chat doesn't exist or isn't yours.";
    if (status === 429) {
      return "You've reached your monthly usage limit. Visit /pricing to upgrade your plan.";
    }
    if (!error.response)
      return "Can't reach the FloBrain server. Check that the backend is running.";
  }
  return "Something went wrong. Try again.";
}

/**
 * Live chat backed by the saved-chat API (/api/brain/chats), the same one the
 * V1 /brain page uses. With no `chatId`, the first send creates a chat and
 * moves to /chats/<id>.
 */
export function useChatSession(chatId?: number): ChatSessionState {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [pendingText, setPendingText] = useState<string | null>(null);
  // Reused on retry so a failed send after create doesn't make a second chat.
  const createdId = useRef<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const chatQuery = useQuery({
    queryKey: v2Keys.chat(chatId ?? "new"),
    queryFn: () => fetchChat(chatId as number),
    enabled: chatId !== undefined,
  });

  const mutation = useMutation<BrainChatDetailApi, unknown, string>({
    mutationFn: async (text) => {
      const controller = new AbortController();
      abortRef.current = controller;
      let id = chatId ?? createdId.current;
      if (id == null) {
        const chat = await createChat(chatTitleFrom(text));
        id = chat.id;
        createdId.current = id;
      }
      // Stop may have been pressed while the chat was being created.
      controller.signal.throwIfAborted();
      return sendChatMessage(id, text, controller.signal);
    },
    onMutate: (text) => setPendingText(text),
    onSuccess: (chat) => {
      queryClient.setQueryData(v2Keys.chat(chat.id), chat);
      void queryClient.invalidateQueries({ queryKey: v2Keys.chats });
      setPendingText(null);
      if (chatId === undefined) router.push(`/chats/${chat.id}`);
    },
  });

  const saved = (chatQuery.data?.messages ?? []).map(apiMessageToChatMessage);
  const messages: ChatMessage[] = pendingText
    ? [
        ...saved,
        {
          id: "pending-user",
          author: "user",
          sentAt: new Date().toISOString(),
          text: pendingText,
        },
      ]
    : saved;

  return {
    messages,
    title: chatQuery.data?.title,
    loading: chatQuery.isLoading,
    loadError: chatQuery.error ? chatErrorMessage(chatQuery.error) : null,
    pending: mutation.isPending,
    sendError: mutation.isError ? chatErrorMessage(mutation.error) : null,
    send: (text) => mutation.mutate(text),
    retry: () => {
      if (pendingText) mutation.mutate(pendingText);
    },
    stop: () => {
      if (!mutation.isPending) return null;
      // This only stops the browser waiting. The API has no cancel call, so the
      // server may still save an answer; refetch so the thread shows what it has.
      abortRef.current?.abort();
      const text = pendingText;
      setPendingText(null);
      mutation.reset();
      const savedId = chatId ?? createdId.current;
      if (savedId != null) {
        void queryClient.invalidateQueries({ queryKey: v2Keys.chat(savedId) });
      }
      return text;
    },
    takeFailedPrompt: () => {
      if (!mutation.isError) return null;
      const text = pendingText;
      setPendingText(null);
      mutation.reset();
      return text;
    },
  };
}
