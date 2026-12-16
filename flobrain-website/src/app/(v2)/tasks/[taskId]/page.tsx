import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { MyTaskDetailsScreen } from "@/components/v2/tasks/MyTaskDetailsScreen";
import { getMockMyTask, getMockMyTasks } from "@/components/v2/tasks/mockMyTasks";

type MyTaskDetailsPageProps = {
  params: Promise<{ taskId: string }>;
};

export function generateStaticParams() {
  return getMockMyTasks().map((task) => ({ taskId: task.id }));
}

export async function generateMetadata({ params }: MyTaskDetailsPageProps): Promise<Metadata> {
  const { taskId } = await params;
  const task = getMockMyTask(taskId);
  return {
    title: task ? task.title : "Task details",
  };
}

export default async function MyTaskDetailsPage({ params }: MyTaskDetailsPageProps) {
  const { taskId } = await params;
  const task = getMockMyTask(taskId);
  if (!task) notFound();
  return <MyTaskDetailsScreen task={task} />;
}
