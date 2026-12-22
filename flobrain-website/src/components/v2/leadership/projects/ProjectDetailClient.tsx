"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { NoPermissionState } from "@/components/states";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import {
  createGoal,
  createMilestone,
  deleteGoal,
  deleteMilestone,
  deleteProject,
  fetchProject,
  projectsKeys,
  updateGoal,
  updateMilestone,
  updateProject,
  type ProjectDetailApi,
  type UpdateProjectPayload,
} from "@/lib/api/projects";
import { teamsKeys } from "@/lib/api/teams";

import { EditProjectPanel } from "./EditProjectPanel";
import { mapProjectDetail } from "./mappers";
import { ProjectDetailsScreen, type ProjectDetailActions } from "./ProjectDetailsScreen";

import "./ProjectDetails.css";

type Change =
  | { kind: "toggleGoal"; goalId: number; done: boolean }
  | { kind: "addGoal"; label: string; tempId: number }
  | { kind: "deleteGoal"; goalId: number }
  | { kind: "addMilestone"; label: string; progress: number; targetDate: string; tempId: number }
  | { kind: "milestoneProgress"; milestoneId: number; progress: number }
  | { kind: "deleteMilestone"; milestoneId: number };

/** The cache as it should look right after the change (rolled back on error). */
export function applyChange(project: ProjectDetailApi, change: Change): ProjectDetailApi {
  switch (change.kind) {
    case "toggleGoal":
      return {
        ...project,
        goals: project.goals.map((g) => (g.id === change.goalId ? { ...g, done: change.done } : g)),
      };
    case "addGoal":
      return { ...project, goals: [...project.goals, { id: change.tempId, label: change.label, done: false }] };
    case "deleteGoal":
      return { ...project, goals: project.goals.filter((g) => g.id !== change.goalId) };
    case "addMilestone":
      return {
        ...project,
        milestones: [
          ...project.milestones,
          {
            id: change.tempId,
            label: change.label,
            progress: change.progress,
            target_date: change.targetDate || null,
          },
        ],
      };
    case "milestoneProgress":
      return {
        ...project,
        milestones: project.milestones.map((m) =>
          m.id === change.milestoneId ? { ...m, progress: change.progress } : m
        ),
      };
    case "deleteMilestone":
      return {
        ...project,
        milestones: project.milestones.filter((m) => m.id !== change.milestoneId),
        timeline: project.timeline.filter((stage) => stage.id !== change.milestoneId),
      };
  }
}

function send(projectId: string, change: Change): Promise<unknown> {
  switch (change.kind) {
    case "toggleGoal":
      return updateGoal(projectId, change.goalId, { done: change.done });
    case "addGoal":
      return createGoal(projectId, change.label);
    case "deleteGoal":
      return deleteGoal(projectId, change.goalId);
    case "addMilestone":
      return createMilestone(projectId, {
        label: change.label,
        progress: change.progress,
        target_date: change.targetDate || null,
      });
    case "milestoneProgress":
      return updateMilestone(projectId, change.milestoneId, { progress: change.progress });
    case "deleteMilestone":
      return deleteMilestone(projectId, change.milestoneId);
  }
}

let tempIds = 0;
/** Negative ids mark optimistic rows until the refetch replaces them. */
function nextTempId(): number {
  tempIds -= 1;
  return tempIds;
}

function Centered({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-full w-full flex-col items-center justify-center gap-3 p-8 text-center">
      {children}
    </div>
  );
}

export function ProjectDetailClient({ projectId }: { projectId: string }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const detailKey = projectsKeys.detail(projectId);
  const [editing, setEditing] = useState(false);
  const [feedback, setFeedback] = useState("");

  const query = useQuery({
    queryKey: detailKey,
    queryFn: () => fetchProject(projectId),
    retry: false,
  });

  async function refreshLists() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: projectsKeys.all, exact: true }),
      queryClient.invalidateQueries({ queryKey: projectsKeys.deadlines }),
      queryClient.invalidateQueries({ queryKey: teamsKeys.all }),
    ]);
  }

  const itemMutation = useMutation({
    mutationFn: (change: Change) => send(projectId, change),
    onMutate: async (change) => {
      setFeedback("");
      await queryClient.cancelQueries({ queryKey: detailKey });
      const previous = queryClient.getQueryData<ProjectDetailApi>(detailKey);
      if (previous) queryClient.setQueryData(detailKey, applyChange(previous, change));
      return { previous };
    },
    onError: (error, _change, context) => {
      if (context?.previous) queryClient.setQueryData(detailKey, context.previous);
      setFeedback(apiErrorMessage(error, "Couldn't save that change."));
    },
    onSettled: async () => {
      // Progress and the timeline are computed by the server.
      await queryClient.invalidateQueries({ queryKey: detailKey });
      await refreshLists();
    },
  });

  const updateMutation = useMutation({
    mutationFn: (payload: UpdateProjectPayload) => updateProject(projectId, payload),
    onMutate: () => setFeedback(""),
    onSuccess: async (project) => {
      queryClient.setQueryData(detailKey, project);
      setEditing(false);
      await refreshLists();
    },
    onError: (error) => setFeedback(apiErrorMessage(error, "Couldn't save the project.")),
  });

  const deleteMutation = useMutation({
    mutationFn: () => deleteProject(projectId),
    onMutate: () => setFeedback(""),
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: detailKey });
      await refreshLists();
      router.push("/leadership/projects");
    },
    onError: (error) => setFeedback(apiErrorMessage(error, "Couldn't delete the project.")),
  });

  if (query.isPending) {
    return (
      <Centered>
        <p role="status" className="text-sm" style={{ color: "var(--fb-v2-text-muted)" }}>
          Loading project…
        </p>
      </Centered>
    );
  }

  if (query.isError) {
    const status = apiErrorStatus(query.error);
    if (status === 403) return <NoPermissionState description="You don't have access to this project." />;
    return (
      <Centered>
        <p role="alert" className="text-sm" style={{ color: "var(--fb-v2-error)" }}>
          {status === 404 ? "Project not found." : apiErrorMessage(query.error, "Couldn't load the project.")}
        </p>
        <Link
          href="/leadership/projects"
          className="text-sm underline underline-offset-4"
          style={{ color: "var(--fb-v2-text-muted)" }}
        >
          Back to Projects
        </Link>
      </Centered>
    );
  }

  const data = query.data;
  const run = (change: Change) => {
    // Rows still waiting for their real id can't be changed yet.
    const id = "goalId" in change ? change.goalId : "milestoneId" in change ? change.milestoneId : 0;
    if (id < 0) return;
    itemMutation.mutate(change);
  };
  const actions: ProjectDetailActions | undefined = data.can_edit
    ? {
        toggleGoal: (goalId, done) => run({ kind: "toggleGoal", goalId: Number(goalId), done }),
        addGoal: (label) => run({ kind: "addGoal", label, tempId: nextTempId() }),
        deleteGoal: (goalId) => run({ kind: "deleteGoal", goalId: Number(goalId) }),
        addMilestone: (input) => run({ kind: "addMilestone", ...input, tempId: nextTempId() }),
        updateMilestoneProgress: (milestoneId, progress) =>
          run({ kind: "milestoneProgress", milestoneId: Number(milestoneId), progress }),
        deleteMilestone: (milestoneId) =>
          run({ kind: "deleteMilestone", milestoneId: Number(milestoneId) }),
      }
    : undefined;

  return (
    <ProjectDetailsScreen
      project={mapProjectDetail(data)}
      actions={actions}
      feedback={feedback}
      onEdit={data.can_edit ? () => setEditing((open) => !open) : undefined}
      onDelete={data.can_delete ? () => deleteMutation.mutate() : undefined}
      deleting={deleteMutation.isPending}
      editor={
        editing ? (
          <EditProjectPanel
            project={data}
            saving={updateMutation.isPending}
            onSave={(payload) => updateMutation.mutate(payload)}
            onCancel={() => setEditing(false)}
          />
        ) : null
      }
    />
  );
}
