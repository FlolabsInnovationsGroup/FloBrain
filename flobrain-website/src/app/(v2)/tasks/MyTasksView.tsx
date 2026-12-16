"use client";

import { useQuery } from "@tanstack/react-query";
import { getMockMyTasks } from "@/components/v2/tasks/mockMyTasks";
import { MyTasksScreen } from "@/components/v2/tasks/MyTasksScreen";
import {
  fetchTasksAssignedToMe,
  fetchTasksCreatedByMe,
  v2Keys,
  type AssignedTaskApi,
} from "@/lib/v2-api";
import type { Task } from "@/types/task";

function mapApiTask(t: AssignedTaskApi): Task {
  return {
    id: t.id,
    title: t.title,
    description: t.description,
    project: { id: String(t.board.id), name: t.board.name },
    team: { id: String(t.board.id), name: t.board.name },
    projectManager: { id: "", name: "" },
    createdBy: { id: t.created_by, name: "" },
    assignedTo: t.assigned_to ? [t.assigned_to] : [],
    dueDate: t.due_date ?? "",
    priority: t.priority,
    status: t.status,
    sections: {
      objective: "",
      context: "",
      requirements: [],
      steps: [],
      deliverables: [],
      acceptanceCriteria: [],
    },
    createdAt: t.created_at,
    updatedAt: t.updated_at,
  };
}

function dedupeById(tasks: Task[]): Task[] {
  const seen = new Set<string>();

  return tasks.filter((task) => {
    if (seen.has(task.id)) return false;

    seen.add(task.id);
    return true;
  });
}

export function MyTasksView() {
  const { data: assigned, isLoading: assignedLoading } = useQuery({
    queryKey: v2Keys.tasksAssignedToMe,
    queryFn: fetchTasksAssignedToMe,
    retry: false,
  });

  const { data: created, isLoading: createdLoading } = useQuery({
    queryKey: v2Keys.tasksCreatedByMe,
    queryFn: fetchTasksCreatedByMe,
    retry: false,
  });

  const apiTasks = dedupeById([...(assigned ?? []), ...(created ?? [])].map(mapApiTask));
  const loading = assignedLoading || createdLoading;
  // Fall back to the prototype rows while the API is unavailable or empty.
  const tasks = !loading && apiTasks.length === 0 ? getMockMyTasks() : apiTasks;

  return <MyTasksScreen tasks={tasks.length > 0 ? tasks : undefined} />;
}
