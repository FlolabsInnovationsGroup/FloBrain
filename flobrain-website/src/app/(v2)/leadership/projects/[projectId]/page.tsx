import type { Metadata } from "next";

import { ProjectDetailClient } from "@/components/v2/leadership/projects/ProjectDetailClient";

type ProjectDetailsPageProps = {
  params: Promise<{ projectId: string }>;
};

export const metadata: Metadata = { title: "Project Details" };

export default async function ProjectDetailsPage({ params }: ProjectDetailsPageProps) {
  const { projectId } = await params;
  return <ProjectDetailClient projectId={projectId} />;
}
