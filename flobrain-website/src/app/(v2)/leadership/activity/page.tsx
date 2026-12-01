import type { Metadata } from "next";
import { ActivityLogsView } from "./ActivityLogsView";

export const metadata: Metadata = {
  title: "Activity Logs",
  description: "Time and activity across FloBrain interns, projects and teams.",
};

export default function LeadershipActivityPage() {
  return <ActivityLogsView />;
}
