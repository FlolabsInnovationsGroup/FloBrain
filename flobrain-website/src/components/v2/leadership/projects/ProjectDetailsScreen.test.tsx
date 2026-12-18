import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ProjectDetailsScreen, type ProjectDetailActions } from "./ProjectDetailsScreen";
import type { ProjectDetail } from "./types";

const project: ProjectDetail = {
  id: "1",
  name: "FloHealth",
  teamLead: "Mohamed",
  team: "UX/UI Design",
  interns: 12,
  progress: 68,
  status: "On Track",
  targetDate: "Nov 30, 2026",
  description: "Companion app",
  projectType: "Product (MVP)",
  tasks: 7,
  goals: [
    { id: "1", label: "Finalize project scope & MVP", done: true },
    { id: "2", label: "Prepare for MVP release", done: false },
  ],
  milestones: [
    { id: "5", label: "Prototype & Testing", progress: 60, targetDate: "2026-08-01" },
    { id: "6", label: "Launch", progress: 0, targetDate: "" },
  ],
  timeline: [{ id: "5", label: "Prototype & Testing", date: "Aug 1, 2026", state: "current" }],
  canEdit: true,
};

function actions(): ProjectDetailActions {
  return {
    toggleGoal: vi.fn(),
    addGoal: vi.fn(),
    deleteGoal: vi.fn(),
    addMilestone: vi.fn(),
    updateMilestoneProgress: vi.fn(),
    deleteMilestone: vi.fn(),
  };
}

describe("ProjectDetailsScreen", () => {
  it("renders the header, summary, goals, milestones and key details", () => {
    render(<ProjectDetailsScreen project={project} />);

    expect(screen.getByRole("heading", { name: "FloHealth" })).toBeInTheDocument();
    expect(screen.getByText("ON TRACK")).toBeInTheDocument();
    expect(screen.getByText("Team: UX/UI Design")).toBeInTheDocument();
    expect(screen.getByText("Project Lead: Mohamed")).toBeInTheDocument();
    const summary = screen.getByRole("region", { name: "Project summary" });
    expect(within(summary).getByText("7")).toBeInTheDocument();
    expect(within(summary).getByRole("progressbar", { name: "Project progress" })).toHaveAttribute(
      "aria-valuenow",
      "68"
    );
    expect(screen.getByLabelText("Finalize project scope & MVP")).toBeChecked();
    expect(
      screen.getByRole("progressbar", { name: "Prototype & Testing progress" })
    ).toHaveAttribute("aria-valuenow", "60");
    expect(screen.getByText("Aug 1, 2026")).toBeInTheDocument();
    expect(screen.getByText("Product (MVP)")).toBeInTheDocument();
  });

  it("is read-only without actions", () => {
    render(<ProjectDetailsScreen project={project} />);
    expect(screen.getByLabelText("Prepare for MVP release")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Edit Project" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add milestone" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Delete/ })).not.toBeInTheDocument();
  });

  it("toggles, adds and deletes goals (after confirming)", () => {
    const a = actions();
    render(<ProjectDetailsScreen project={project} actions={a} />);

    fireEvent.click(screen.getByLabelText("Prepare for MVP release"));
    expect(a.toggleGoal).toHaveBeenCalledWith("2", true);

    const form = screen.getByRole("form", { name: "New goal" });
    fireEvent.submit(form);
    expect(within(form).getByRole("alert")).toHaveTextContent("Enter a label.");
    fireEvent.change(within(form).getByLabelText("New goal"), { target: { value: "  Ship  " } });
    fireEvent.submit(form);
    expect(a.addGoal).toHaveBeenCalledWith("Ship");

    fireEvent.click(screen.getByRole("button", { name: "Delete goal Prepare for MVP release" }));
    expect(a.deleteGoal).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete" }));
    expect(a.deleteGoal).toHaveBeenCalledWith("2");
  });

  it("adds milestones, edits progress and deletes after confirming", () => {
    const a = actions();
    render(<ProjectDetailsScreen project={project} actions={a} />);

    fireEvent.click(screen.getByRole("button", { name: "Add milestone" }));
    const form = screen.getByRole("form", { name: "New milestone" });
    fireEvent.change(within(form).getByLabelText("Milestone"), { target: { value: "Beta" } });
    fireEvent.change(within(form).getByLabelText("Progress %"), { target: { value: "150" } });
    fireEvent.submit(form);
    expect(within(form).getByRole("alert")).toHaveTextContent("0 to 100");
    fireEvent.change(within(form).getByLabelText("Progress %"), { target: { value: "20" } });
    fireEvent.change(within(form).getByLabelText("Target date"), { target: { value: "2027-01-10" } });
    fireEvent.submit(form);
    expect(a.addMilestone).toHaveBeenCalledWith({ label: "Beta", progress: 20, targetDate: "2027-01-10" });

    const progress = screen.getByLabelText("Prototype & Testing progress percent");
    fireEvent.change(progress, { target: { value: "80" } });
    fireEvent.blur(progress);
    expect(a.updateMilestoneProgress).toHaveBeenCalledWith("5", 80);

    fireEvent.click(screen.getByRole("button", { name: "Delete milestone Launch" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete" }));
    expect(a.deleteMilestone).toHaveBeenCalledWith("6");
  });

  it("asks before deleting the project", () => {
    const onDelete = vi.fn();
    render(<ProjectDetailsScreen project={project} actions={actions()} onDelete={onDelete} onEdit={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Delete Project" }));
    expect(onDelete).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete project" }));
    expect(onDelete).toHaveBeenCalled();
  });
});
