import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { MyTaskDetailsView } from "@/components/v2/tasks/MyTaskDetailsView";
import { parseTaskId } from "@/lib/api/tasks";

type MyTaskDetailsPageProps = {
  params: Promise<{ taskId: string }>;
};

export const metadata: Metadata = {
  title: "Task details",
};

export default async function MyTaskDetailsPage({ params }: MyTaskDetailsPageProps) {
  const { taskId } = await params;
  const id = parseTaskId(taskId);
  if (id === null) notFound();
  return <MyTaskDetailsView taskId={id} />;
}
