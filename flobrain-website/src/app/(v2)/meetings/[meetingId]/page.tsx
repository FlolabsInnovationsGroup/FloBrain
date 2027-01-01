import type { Metadata } from "next";

import { MeetingRoom } from "@/components/v2/meetings/MeetingRoom";

type MeetingRoomPageProps = {
  params: Promise<{ meetingId: string }>;
};

export const metadata: Metadata = {
  title: "Meeting",
};

export default async function MeetingRoomPage({ params }: MeetingRoomPageProps) {
  const { meetingId } = await params;
  return <MeetingRoom meetingId={decodeURIComponent(meetingId)} />;
}
