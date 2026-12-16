import type { Metadata } from "next";
import LeadershipActivityLogPanel from "@/components/v2/leadership/activity/LeadershipActivityLogPanel";

export const metadata: Metadata = {
  title: "Team Activity",
};

export default function LeadershipActivityPage() {
  return <LeadershipActivityLogPanel />;
}
