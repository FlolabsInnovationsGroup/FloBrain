"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import { fetchProjects, v2Keys } from "@/lib/v2-api";

import { buildProjectDetail, getMockProjectDetail, mapProject } from "../../../components/mockData";
import { ProjectDetailsScreen } from "../ProjectDetailsScreen";

export function ProjectDetailClient({ projectId }: { projectId: string }) {
  const { data, isLoading } = useQuery({
    queryKey: v2Keys.projects,
    queryFn: fetchProjects,
    retry: false,
  });

  if (isLoading) {
    return (
      <div className="flex h-full w-full items-center justify-center p-8">
        <p className="text-sm" style={{ color: "var(--fb-v2-text-muted)" }}>
          Loading project…
        </p>
      </div>
    );
  }

  const apiProject = data?.find((project) => String(project.id) === projectId);
  // Fall back to the sample project when the API is unavailable or returns nothing.
  const project = apiProject
    ? buildProjectDetail(mapProject(apiProject))
    : getMockProjectDetail(projectId);

  if (!project) {
    return (
      <div className="flex h-full w-full flex-col items-center justify-center gap-3 p-8 text-center">
        <p className="text-sm" style={{ color: "var(--fb-v2-error)" }}>
          Project not found.
        </p>
        <Link
          href="/leadership/projects"
          className="text-sm underline underline-offset-4"
          style={{ color: "var(--fb-v2-text-muted)" }}
        >
          Back to Projects
        </Link>
      </div>
    );
  }

  return <ProjectDetailsScreen project={project} />;
}
