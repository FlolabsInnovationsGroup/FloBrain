import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { MeetingsScreen } from "@/components/v2/meetings/MeetingsScreen";
import { getMockMeetingRoom } from "@/components/v2/meetings/meetingMockData";

type MeetingRoomPageProps = {
  params: Promise<{ meetingId: string }>;
};

export const metadata: Metadata = {
  title: "Meeting",
};

export default async function MeetingRoomPage({ params }: MeetingRoomPageProps) {
  const { meetingId } = await params;
  const room = getMockMeetingRoom(decodeURIComponent(meetingId));
  if (!room) notFound();

  return <MeetingsScreen room={room} initialState={room.id === "ux-ui-design-weekly" ? "active" : "waiting"} />;
}
