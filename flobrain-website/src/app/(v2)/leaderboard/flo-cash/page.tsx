import type { Metadata } from "next";
import { FloCashScreen } from "@/components/v2/leaderboard/flo-cash/FloCashScreen";
import { FLO_CASH_DATA } from "@/components/v2/leaderboard/flo-cash/mockData";

export const metadata: Metadata = {
  title: "Flo-Cash",
};

export default function LeaderboardFloCashPage() {
  return <FloCashScreen data={FLO_CASH_DATA} />;
}
