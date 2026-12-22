import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";

import { ViewTasksScreen } from "./ViewTasksScreen";
import { mockTasks } from "./mockTasks";

describe("ViewTasksScreen", () => {
  it("renders the confirmed meeting columns and task rows", () => {
    render(<ViewTasksScreen tasks={mockTasks} />);

    expect(screen.queryByRole("heading")).not.toBeInTheDocument();
    for (const label of ["TASK", "Created by:", "Assigned to:", "STATUS", "DUE DATE"]) {
      expect(screen.getByRole("columnheader", { name: label })).toBeInTheDocument();
    }

    expect(
      screen.getByRole("link", { name: "Update Product Structure and Web Experience" })
    ).toHaveAttribute("href", "/leadership/tasks/task-1");
    expect(screen.getByText("Mohamed A.")).toBeInTheDocument();
    expect(screen.getAllByText("Claudia L., Serina Z.").length).toBeGreaterThan(0);
  });

  it("filters rows by status", () => {
    render(
      <ViewTasksScreen
        tasks={[
          { ...mockTasks[0], status: "active" },
          { ...mockTasks[1], id: "task-pending", status: "pending", title: "Pending Review" },
        ]}
      />
    );

    fireEvent.change(screen.getByLabelText("Filter tasks by status"), {
      target: { value: "pending" },
    });

    expect(screen.getByRole("link", { name: "Pending Review" })).toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: "Update Product Structure and Web Experience" })
    ).not.toBeInTheDocument();
  });

  it("lets callers change a task's status from the list", () => {
    const onStatusChange = vi.fn();
    render(<ViewTasksScreen tasks={[mockTasks[0]]} onStatusChange={onStatusChange} />);

    fireEvent.change(screen.getByRole("combobox", { name: `Status of ${mockTasks[0].title}` }), {
      target: { value: "completed" },
    });
    expect(onStatusChange).toHaveBeenCalledWith(mockTasks[0], "completed");
  });

  it("shows an empty state when nothing matches", () => {
    render(<ViewTasksScreen tasks={[]} />);
    expect(screen.getByText("No tasks yet.")).toBeInTheDocument();
  });
});
