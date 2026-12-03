import type { Metadata } from "next";
import { GroupChat } from "./components/GroupChat";

export const metadata: Metadata = {
  title: "Chats",
};

export default function MyChatsPage() {
  return <GroupChat />;
}
