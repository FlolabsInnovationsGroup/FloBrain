import { screen } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import { getMockTasks } from "@/components/v2/tasks/mockTasks";
import { TasksView } from "./TasksView";

vi.mock("@/lib/v2-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/v2-api")>();
  return {
    ...actual,
    fetchTasksCreatedByMe: vi.fn().mockResolvedValue([]),
  };
});

describe("TasksView", () => {
  it("falls back to mock tasks when the API returns no data", async () => {
    renderWithProviders(<TasksView />);

    expect(
      await screen.findByRole("link", { name: getMockTasks()[0].title })
    ).toBeInTheDocument();

    for (const task of getMockTasks()) {
      expect(screen.getByRole("link", { name: task.title })).toBeInTheDocument();
    }
  });
});
