import type { Metadata } from "next";
import { GroupChat } from "./components/GroupChat";

export const metadata: Metadata = {
  title: "Flo-Chat",
};

/** Flo-Chat: group chat and direct messages between people. The AI chat is CHAT AI, at /ai-buddies. */
export default function FloChatPage() {
  return <GroupChat />;
}
