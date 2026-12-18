import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { TaskDetailsView } from "@/components/v2/tasks/TaskDetailsView";
import { parseTaskId } from "@/lib/api/tasks";

type TaskDetailsPageProps = {
  params: Promise<{ taskId: string }>;
};

export const metadata: Metadata = {
  title: "Task Details",
};

export default async function TaskDetailsPage({ params }: TaskDetailsPageProps) {
  const { taskId } = await params;
  const id = parseTaskId(taskId);
  if (id === null) notFound();
  return <TaskDetailsView taskId={id} />;
}
