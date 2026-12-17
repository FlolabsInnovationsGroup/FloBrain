import type { ReactNode } from "react";
import { notFound } from "next/navigation";

import { MeetingLobbyLayout } from "@/components/v2/meetings/lobby/MeetingLobbyLayout";
import { MeetingLobbyProvider } from "@/components/v2/meetings/lobby/MeetingLobbyProvider";
import { getMockMeetingLobby } from "@/components/v2/meetings/lobby/lobbyMockData";

type MeetingJoinLayoutProps = {
  children: ReactNode;
  params: Promise<{ meetingId: string }>;
};

/**
 * Shared frame for /meetings/[meetingId]/join and /waiting. Because it is a layout,
 * device choices made on one screen are still set on the other.
 */
export default async function MeetingJoinLayout({ children, params }: MeetingJoinLayoutProps) {
  const { meetingId } = await params;
  // TODO(api): fetch the meeting, recordings, devices and waiting room.
  const lobby = getMockMeetingLobby(decodeURIComponent(meetingId));
  if (!lobby) notFound();

  return (
    <MeetingLobbyProvider lobby={lobby}>
      <MeetingLobbyLayout>{children}</MeetingLobbyLayout>
    </MeetingLobbyProvider>
  );
}
