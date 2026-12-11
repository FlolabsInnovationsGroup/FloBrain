import type { Metadata } from "next";
import { ProjectsOverview } from "@/components/v2/leadership/projects/ProjectsOverview";

export const metadata: Metadata = {
  title: "Projects",
  description: "View projects, team leads, progress, and target dates.",
};

export default function LeadershipProjectsPage() {
  return <ProjectsOverview />;
}
