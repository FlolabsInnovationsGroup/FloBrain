import type { Metadata } from "next";
import { MeetingsHomeScreen } from "@/components/v2/meetings/home/MeetingsHomeScreen";

export const metadata: Metadata = {
  title: "Meeting Recordings",
};

export default function MeetingRecordingsPage() {
  return <MeetingsHomeScreen tab="recordings" />;
}
