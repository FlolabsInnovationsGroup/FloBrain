import type { Metadata } from "next";
import { LeadershipOverview } from "@/components/v2/leadership/LeadershipOverview";

export const metadata: Metadata = {
  title: "Leaderboard",
};

export default function LeadershipIndexPage() {
  return <LeadershipOverview />;
}
