import { fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/render";
import { assignmentTask, emptyBoard } from "@/components/v2/tasks/taskFixtures";
import { MyTasksView } from "./MyTasksView";

const v2 = vi.hoisted(() => ({
  fetchTasksAssignedToMe: vi.fn(),
  fetchTasksCreatedByMe: vi.fn(),
}));
vi.mock("@/lib/v2-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/v2-api")>()),
  ...v2,
}));

const tasksApi = vi.hoisted(() => ({
  fetchTaskReport: vi.fn(),
  fetchTaskBoard: vi.fn(),
}));
vi.mock("@/lib/api/tasks", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/tasks")>()),
  ...tasksApi,
}));

beforeEach(() => {
  v2.fetchTasksAssignedToMe.mockResolvedValue([assignmentTask({ id: 1, title: "Assigned task" })]);
  // The same task can be both assigned to me and created by me: shown once.
  v2.fetchTasksCreatedByMe.mockResolvedValue([
    assignmentTask({ id: 1, title: "Assigned task" }),
    assignmentTask({ id: 2, title: "Created task", ui_status: "pending" }),
  ]);
  tasksApi.fetchTaskReport.mockResolvedValue({
    accomplishments: [],
    blockers: [{ id: 3, title: "Blocked thing", assigned_to: null, due_date: null, board: "B" }],
    upcoming_deadlines: [],
  });
  tasksApi.fetchTaskBoard.mockResolvedValue(emptyBoard());
});

describe("MyTasksView", () => {
  it("lists my tasks from the API without duplicates", async () => {
    renderWithProviders(<MyTasksView />);

    expect(await screen.findByText("2 tasks")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Assigned task" })).toHaveAttribute("href", "/tasks/1");
    expect(screen.getByRole("link", { name: "Created task" })).toHaveAttribute("href", "/tasks/2");
  });

  it("shows the task report summary", async () => {
    renderWithProviders(<MyTasksView />);
    expect(await screen.findByRole("link", { name: "Blocked thing" })).toHaveAttribute("href", "/tasks/3");
    expect(tasksApi.fetchTaskReport).toHaveBeenCalledWith({ scope: "all" });
  });

  it("shows an empty state instead of sample rows", async () => {
    v2.fetchTasksAssignedToMe.mockResolvedValue([]);
    v2.fetchTasksCreatedByMe.mockResolvedValue([]);
    renderWithProviders(<MyTasksView />);
    expect(await screen.findByText(/No tasks yet/)).toBeInTheDocument();
  });

  it("shows an error with retry when loading fails", async () => {
    v2.fetchTasksAssignedToMe.mockRejectedValue(new Error("Server down"));
    v2.fetchTasksCreatedByMe.mockRejectedValue(new Error("Server down"));
    renderWithProviders(<MyTasksView />);
    expect(await screen.findByText("Server down")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("switches to the personal kanban board", async () => {
    renderWithProviders(<MyTasksView />);
    fireEvent.click(screen.getByRole("tab", { name: "Personal board" }));
    expect(await screen.findByRole("region", { name: "Personal Board" })).toBeInTheDocument();
    expect(tasksApi.fetchTaskBoard).toHaveBeenCalledWith({ kind: "personal" });
  });
});
