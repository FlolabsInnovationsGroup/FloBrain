import type { Metadata } from "next";

import { WaitingRoom } from "@/components/v2/meetings/lobby/WaitingRoom";

export const metadata: Metadata = {
  title: "Waiting Room",
};

export default function MeetingWaitingPage() {
  return <WaitingRoom />;
}
