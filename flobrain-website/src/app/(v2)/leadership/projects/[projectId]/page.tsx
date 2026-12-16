import type { Metadata } from "next";

import { getMockProjectDetail } from "@/components/v2/leadership/projects/mockData";
import { ProjectDetailClient } from "@/components/v2/leadership/projects/ProjectDetailClient";

type ProjectDetailsPageProps = {
  params: Promise<{ projectId: string }>;
};

export async function generateMetadata({ params }: ProjectDetailsPageProps): Promise<Metadata> {
  const { projectId } = await params;
  const project = getMockProjectDetail(projectId);
  return { title: project?.name ?? "Project Details" };
}

export default async function ProjectDetailsPage({ params }: ProjectDetailsPageProps) {
  const { projectId } = await params;
  return <ProjectDetailClient projectId={projectId} />;
}
