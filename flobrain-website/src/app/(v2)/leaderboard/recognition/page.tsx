import type { Metadata } from "next";
import { RecognitionRoute } from "@/components/v2/leaderboard/recognition/RecognitionRoute";

export const metadata: Metadata = {
  title: "Recognition",
};

export default function LeaderboardRecognitionPage() {
  return <RecognitionRoute />;
}
