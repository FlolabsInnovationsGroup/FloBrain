import type { Metadata } from "next";

import { JoinPreview } from "@/components/v2/meetings/lobby/JoinPreview";

export const metadata: Metadata = {
  title: "Join Meeting",
};

export default function MeetingJoinPage() {
  return <JoinPreview />;
}
