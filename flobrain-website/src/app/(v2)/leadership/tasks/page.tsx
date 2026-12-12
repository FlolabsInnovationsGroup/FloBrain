import type { Metadata } from "next";
import { TasksView } from "@/components/v2/leadership/tasks/TasksView";

export const metadata: Metadata = {
  title: "Tasks",
};

export default function LeadershipTasksPage() {
  return <TasksView />;
}
