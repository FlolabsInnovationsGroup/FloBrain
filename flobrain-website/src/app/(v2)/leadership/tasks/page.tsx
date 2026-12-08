import type { Metadata } from "next";
import { TasksView } from "./components/TasksView";

export const metadata: Metadata = {
  title: "Tasks",
};

export default function LeadershipTasksPage() {
  return <TasksView />;
}
