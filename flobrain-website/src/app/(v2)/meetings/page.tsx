import type { Metadata } from "next";
import { MeetingsHomeScreen } from "@/components/v2/meetings/home/MeetingsHomeScreen";

export const metadata: Metadata = {
  title: "Meetings",
};

export default function MeetingsPage() {
  return <MeetingsHomeScreen tab="meetings" />;
}
