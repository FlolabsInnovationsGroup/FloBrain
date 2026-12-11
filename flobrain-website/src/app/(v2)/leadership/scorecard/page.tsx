import type { Metadata } from "next";
import { ScorecardOverview } from "@/components/v2/leadership/scorecard/ScorecardOverview";

export const metadata: Metadata = {
  title: "Scorecard",
};

export default function LeadershipScorecardPage() {
  return <ScorecardOverview />;
}
