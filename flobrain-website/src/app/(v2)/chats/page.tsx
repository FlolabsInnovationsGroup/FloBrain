import type { Metadata } from "next";
import { FloChat } from "@/components/v2/flochat/FloChat";

export const metadata: Metadata = {
  title: "Flo-Chat",
};

/** Flo-Chat: group chat and direct messages between people. The AI chat is CHAT AI, at /ai-buddies. */
export default function FloChatPage() {
  return <FloChat />;
}
