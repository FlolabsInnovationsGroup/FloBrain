import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/render";
import { assignmentTask, emptyBoard } from "@/components/v2/tasks/taskFixtures";
import { TasksView } from "./TasksView";

const v2 = vi.hoisted(() => ({
  fetchTasksCreatedByMe: vi.fn(),
  fetchTeams: vi.fn(),
}));
vi.mock("@/lib/v2-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/v2-api")>()),
  ...v2,
}));

const tasksApi = vi.hoisted(() => ({
  fetchTaskReport: vi.fn(),
  fetchTaskBoard: vi.fn(),
  updateTask: vi.fn(),
}));
vi.mock("@/lib/api/tasks", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/tasks")>()),
  ...tasksApi,
}));

beforeEach(() => {
  for (const fn of [...Object.values(v2), ...Object.values(tasksApi)]) fn.mockReset();
  v2.fetchTasksCreatedByMe.mockResolvedValue([assignmentTask({ id: 5, title: "Lead task" })]);
  v2.fetchTeams.mockResolvedValue([{ id: 7, name: "UX/UI Design" }]);
  tasksApi.fetchTaskReport.mockResolvedValue({ accomplishments: [], blockers: [], upcoming_deadlines: [] });
  tasksApi.fetchTaskBoard.mockResolvedValue(emptyBoard({ name: "UX/UI Design Board", board_type: "team" }));
});

describe("TasksView", () => {
  it("lists the tasks I created with real names", async () => {
    renderWithProviders(<TasksView />);

    expect(await screen.findByRole("link", { name: "Lead task" })).toHaveAttribute("href", "/leadership/tasks/5");
    expect(screen.getByText("Lena Lead")).toBeInTheDocument();
    expect(screen.getByText("Ivan Intern")).toBeInTheDocument();
  });

  it("changes a task's status and rolls back on error", async () => {
    tasksApi.updateTask.mockRejectedValue(new Error("Only team members can edit"));
    renderWithProviders(<TasksView />);
    const select = await screen.findByRole("combobox", { name: "Status of Lead task" });

    fireEvent.change(select, { target: { value: "completed" } });

    await waitFor(() => expect(tasksApi.updateTask).toHaveBeenCalledWith(5, { status: "completed" }));
    expect(await screen.findByText("Only team members can edit")).toBeInTheDocument();
    await waitFor(() => expect(select).toHaveValue("active"));
  });

  it("shows the team board for the first team", async () => {
    renderWithProviders(<TasksView />);
    fireEvent.click(screen.getByRole("tab", { name: "Team board" }));

    expect(await screen.findByRole("region", { name: "UX/UI Design Board" })).toBeInTheDocument();
    expect(tasksApi.fetchTaskBoard).toHaveBeenCalledWith({ kind: "team", teamId: 7 });
    await waitFor(() => expect(tasksApi.fetchTaskReport).toHaveBeenCalledWith({ team_id: 7 }));
  });
});
