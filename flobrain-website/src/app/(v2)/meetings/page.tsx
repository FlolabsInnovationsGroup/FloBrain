import type { Metadata } from "next";
import { MeetingsScreen } from "@/components/v2/meetings/MeetingsScreen";

export const metadata: Metadata = {
  title: "Meetings",
};

export default function MeetingsPage() {
  return <MeetingsScreen />;
}
