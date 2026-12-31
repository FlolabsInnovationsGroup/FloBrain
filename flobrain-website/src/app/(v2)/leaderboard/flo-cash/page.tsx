import type { Metadata } from "next";
import { FloCashRoute } from "@/components/v2/leaderboard/flo-cash/FloCashRoute";

export const metadata: Metadata = {
  title: "Flo-Cash",
};

export default function LeaderboardFloCashPage() {
  return <FloCashRoute />;
}
