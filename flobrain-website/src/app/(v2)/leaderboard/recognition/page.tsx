import type { Metadata } from "next";
import { RecognitionScreen } from "@/components/v2/leaderboard/recognition/RecognitionScreen";
import { RECOGNITION_DATA } from "@/components/v2/leaderboard/recognition/mockData";

export const metadata: Metadata = {
  title: "Recognition",
};

export default function LeaderboardRecognitionPage() {
  return <RecognitionScreen data={RECOGNITION_DATA} />;
}
