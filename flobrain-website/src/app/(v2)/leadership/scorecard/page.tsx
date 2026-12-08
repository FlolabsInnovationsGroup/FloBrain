import type { Metadata } from "next";
import { ScorecardOverview } from "./components/ScorecardOverview";

export const metadata: Metadata = {
  title: "Scorecard",
};

export default function LeadershipScorecardPage() {
  return <ScorecardOverview />;
}
