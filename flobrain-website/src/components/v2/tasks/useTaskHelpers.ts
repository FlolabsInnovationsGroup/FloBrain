"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";

import { useCurrentUser } from "@/hooks/useCurrentUser";
import { tasksKeys } from "@/lib/api/tasks";

/** The signed-in user's id, or undefined while loading / on error. */
export function useCurrentUserId(): string | undefined {
  return useCurrentUser().data?.id;
}

/** Refreshes every task query (boards, details, lists, reports) after a write. */
export function useInvalidateTasks() {
  const queryClient = useQueryClient();
  return useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: tasksKeys.all });
    void queryClient.invalidateQueries({ queryKey: ["v2", "tasks"] });
  }, [queryClient]);
}

export function formatTaskMoment(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return `${date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  })} · ${date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })}`;
}
