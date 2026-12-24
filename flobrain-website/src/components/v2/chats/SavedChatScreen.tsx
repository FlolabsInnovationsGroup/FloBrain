"use client";

import { ChatScreen } from "./ChatScreen";
import { useChatSession } from "./useChatSession";

/** A saved chat from /api/brain/chats, shown in the "Chat response" design. */
export function SavedChatScreen({ chatId }: { chatId: number }) {
  const session = useChatSession(chatId);

  return (
    <ChatScreen
      title={session.title || "Chat"}
      subtitle="Chat · Saved automatically"
      session={session}
      modelPicker
      allowChatActions
    />
  );
}
