"use client";

import { useQuery } from "@tanstack/react-query";

import { apiErrorStatus } from "@/lib/api/common";
import { fetchUpcomingDeadlines, projectsKeys, type DeadlineItem } from "@/lib/api/projects";
import { formatIsoDate } from "@/lib/v2-api";
import DataTable from "./DataTable";

export type Milestone = {
  id: number | string;
  projectName: string;
  type: "Milestone" | "Deadline";
  team: string;
  targetDate: string;
};

type DeadlinesMilestonesProps = {
  /**
   * Rows to show. Leave out to load real project milestones and deadlines
   * (GET /api/projects/ + each project's milestones).
   */
  milestones?: Milestone[];
  showViewAll?: boolean;
};

export function toMilestoneRow(item: DeadlineItem): Milestone {
  return {
    id: item.id,
    projectName: item.type === "Milestone" ? `${item.projectName}: ${item.label}` : item.projectName,
    type: item.type,
    team: item.team,
    targetDate: formatIsoDate(item.targetDate),
  };
}

function MilestoneTable({
  milestones,
  showViewAll,
  message,
}: {
  milestones: Milestone[];
  showViewAll?: boolean;
  message?: string;
}) {
  return (
    <DataTable
      title="DEADLINES / MILESTONES"
      headings={["Project Name", "Type", "Team", "Target Date"]}
      viewAllHref={showViewAll ? "/leadership/projects" : undefined}
      viewAllLabel="View all projects"
    >
      {message ? (
        <tr>
          <td colSpan={4}>{message}</td>
        </tr>
      ) : (
        milestones.map((milestone) => (
          <tr key={milestone.id}>
            <td>{milestone.projectName}</td>
            <td>{milestone.type}</td>
            <td>{milestone.team}</td>
            <td>{milestone.targetDate}</td>
          </tr>
        ))
      )}
    </DataTable>
  );
}

function LiveDeadlinesMilestones({ showViewAll }: { showViewAll?: boolean }) {
  const { data, isPending, isError, error } = useQuery({
    queryKey: projectsKeys.deadlines,
    queryFn: () => fetchUpcomingDeadlines(),
    staleTime: 60_000,
  });

  let message: string | undefined;
  if (isPending) message = "Loading deadlines…";
  else if (isError)
    message =
      apiErrorStatus(error) === 403
        ? "You don't have permission to view projects."
        : "Couldn't load deadlines.";
  else if (data.length === 0) message = "No upcoming deadlines or milestones.";

  return (
    <MilestoneTable
      milestones={(data ?? []).map(toMilestoneRow)}
      showViewAll={showViewAll}
      message={message}
    />
  );
}

export default function DeadlinesMilestones({ milestones, showViewAll }: DeadlinesMilestonesProps) {
  if (milestones === undefined) return <LiveDeadlinesMilestones showViewAll={showViewAll} />;
  return <MilestoneTable milestones={milestones} showViewAll={showViewAll} />;
}
