import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SavedChatScreen } from "@/components/v2/chats/SavedChatScreen";

export const metadata: Metadata = {
  title: "Chat",
};

type ChatPageProps = {
  params: Promise<{ chatId: string }>;
};

export default async function ChatPage({ params }: ChatPageProps) {
  const { chatId } = await params;
  const id = Number(chatId);
  if (!Number.isInteger(id) || id <= 0) notFound();

  return <SavedChatScreen key={id} chatId={id} />;
}
