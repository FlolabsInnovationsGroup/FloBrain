"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import type { BrainChatApi, BrainChatDetailApi, BrainMessageApi } from "@/lib/api";
import {
  createChat,
  deleteAiChat,
  fetchChat,
  fetchChats,
  renameAiChat,
  sendChatMessage,
  submitMessageFeedback,
  v2Keys,
} from "@/lib/v2-api";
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
  sendWithModel?: (text: string, model: string) => void;
  rename?: (title: string) => Promise<void>;
  deleteChat?: () => Promise<void>;
  retry: () => void;
  /** Submit or update feedback for an assistant message. */
  feedback?: (messageId: string, rating: "up" | "down") => Promise<void>;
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

    if (status === 401 || status === 403) {
      return "Sign in to chat with FloBrain.";
    }

    if (status === 404) {
      return "This chat doesn't exist or isn't yours.";
    }

    if (status === 429) {
      return "You've reached your monthly usage limit. Visit /pricing to upgrade your plan.";
    }

    if (!error.response) {
      return "Can't reach the FloBrain server. Check that the backend is running.";
    }
  }

  return "Something went wrong. Try again.";
}

/**
 * Live chat backed by the saved-chat API (/api/brain/chats), the same one the
 * V1 /brain page uses. With no `chatId`, the first send creates a chat and
 * moves to /ai-buddies/<id>.
 */
export function useChatSession(chatId?: number): ChatSessionState {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [pendingText, setPendingText] = useState<string | null>(null);
  const [titleOverride, setTitleOverride] = useState<string | null>(null);
  const lastSubmission = useRef<{ text: string; model: string } | null>(null);

  // Reused on retry so a failed send after create doesn't make a second chat.
  const createdId = useRef<number | null>(null);

  const chatQuery = useQuery({
    queryKey: v2Keys.chat(chatId ?? "new"),
    queryFn: () => fetchChat(chatId as number),
    enabled: chatId !== undefined,
  });
  const chatsQuery = useQuery({
    queryKey: v2Keys.chats,
    queryFn: fetchChats,
    enabled: chatId !== undefined,
  });

  const mutation = useMutation<BrainChatDetailApi, unknown, { text: string; model: string }>({
    mutationFn: async ({ text, model }) => {
      let id = chatId ?? createdId.current;

      if (id == null) {
        const chat = await createChat(chatTitleFrom(text));
        id = chat.id;
        createdId.current = id;
      }

      return model === "auto" ? sendChatMessage(id, text) : sendChatMessage(id, text, model);
    },
    onMutate: ({ text }) => setPendingText(text),
    onSuccess: (chat) => {
      queryClient.setQueryData(v2Keys.chat(chat.id), chat);
      void queryClient.invalidateQueries({ queryKey: v2Keys.chats });
      setPendingText(null);

      if (chatId === undefined) {
        router.push(`/ai-buddies/${chat.id}`);
      }
    },
  });

  async function rename(title: string) {
    if (chatId === undefined) return;
    try {
      const updated = await renameAiChat(chatId, title);
      setTitleOverride(updated.title);
      queryClient.setQueryData(v2Keys.chat(chatId), updated);
      void queryClient.invalidateQueries({ queryKey: v2Keys.chats });
    } catch (mutationError) {
      // Some backend failures happen after the write commits (for example,
      // while serializing the chat response). Confirm the persisted state via
      // the lightweight list endpoint before reporting a failure to the user.
      const chats = await fetchChats();
      const persistedChat = chats.find((chat) => chat.id === chatId);
      if (persistedChat?.title !== title) throw mutationError;

      setTitleOverride(persistedChat.title);
      queryClient.setQueryData(v2Keys.chats, chats);
      queryClient.setQueryData<BrainChatDetailApi>(v2Keys.chat(chatId), (current) =>
        current
          ? { ...current, title: persistedChat.title, timestamp: persistedChat.timestamp }
          : current
      );
    }
  }

  async function deleteChat() {
    if (chatId === undefined) return;
    try {
      await deleteAiChat(chatId);
    } catch (mutationError) {
      const chats = await fetchChats();
      if (chats.some((chat) => chat.id === chatId)) throw mutationError;
      queryClient.setQueryData(v2Keys.chats, chats);
    }
    queryClient.removeQueries({ queryKey: v2Keys.chat(chatId) });
    void queryClient.invalidateQueries({ queryKey: v2Keys.chats });
    router.replace("/ai-buddies");
  }

  /**
   * Submit feedback for an assistant message.
   * API message IDs use the "msg-123" format, while the backend endpoint
   * expects the numeric database ID (123).
   */
  async function feedback(messageId: string, rating: "up" | "down"): Promise<void> {
    const match = /^msg-([1-9]\d*)$/.exec(messageId);

    if (!match) {
      throw new Error("Invalid message ID.");
    }

    const numericId = Number(match[1]);

    if (!Number.isSafeInteger(numericId)) {
      throw new Error("Invalid message ID.");
    }

    await submitMessageFeedback(numericId, { rating });
  }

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
    title:
      titleOverride ??
      chatQuery.data?.title ??
      chatsQuery.data?.find((chat: BrainChatApi) => chat.id === chatId)?.title,
    loading: chatQuery.isLoading,
    loadError: chatQuery.error ? chatErrorMessage(chatQuery.error) : null,
    pending: mutation.isPending,
    sendError: mutation.isError ? chatErrorMessage(mutation.error) : null,
    send: (text) => {
      lastSubmission.current = { text, model: "auto" };
      mutation.mutate(lastSubmission.current);
    },
    sendWithModel: (text, model) => {
      lastSubmission.current = { text, model };
      mutation.mutate(lastSubmission.current);
    },
    rename,
    deleteChat,
    retry: () => {
      if (pendingText && lastSubmission.current) {
        mutation.mutate(lastSubmission.current);
      }
    },
    feedback,
  };
}
