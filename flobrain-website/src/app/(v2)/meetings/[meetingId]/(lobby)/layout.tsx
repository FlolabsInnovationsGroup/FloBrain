import type { ReactNode } from "react";

import { MeetingLobbyLayout } from "@/components/v2/meetings/lobby/MeetingLobbyLayout";
import { MeetingLobbyLoader } from "@/components/v2/meetings/lobby/MeetingLobbyLoader";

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
  return (
    <MeetingLobbyLoader meetingId={decodeURIComponent(meetingId)}>
      <MeetingLobbyLayout>{children}</MeetingLobbyLayout>
    </MeetingLobbyLoader>
  );
}
