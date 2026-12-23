import type { Metadata } from "next";
import { ChallengesScreen } from "@/components/v2/leaderboard/challenges/ChallengesScreen";
import { CHALLENGES_DATA } from "@/components/v2/leaderboard/challenges/mockData";

export const metadata: Metadata = {
  title: "Challenges",
};

export default function LeaderboardChallengesPage() {
  return <ChallengesScreen data={CHALLENGES_DATA} />;
}
