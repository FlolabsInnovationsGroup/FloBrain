import type { Metadata } from "next";
import { LeaderboardOverview } from "@/components/v2/leaderboard/LeaderboardOverview";
import { LEADERBOARD_OVERVIEW_DATA } from "@/components/v2/leaderboard/mockData";

export const metadata: Metadata = {
  title: "Leaderboard",
};

export default function LeaderboardPage() {
  return <LeaderboardOverview data={LEADERBOARD_OVERVIEW_DATA} />;
}
