import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { getMockProjectDetail } from "./mockData";
import { ProjectDetailsScreen } from "./ProjectDetailsScreen";

const project = getMockProjectDetail("1");

if (!project) throw new Error("Expected the FloHealth sample project.");

describe("ProjectDetailsScreen", () => {
  it("renders the project header, summary, and actions", () => {
    render(<ProjectDetailsScreen project={project} />);

    expect(screen.getByRole("heading", { name: "FloHealth" })).toBeInTheDocument();
    expect(screen.getByText("ON TRACK")).toBeInTheDocument();
    expect(screen.getByText("Team: UX/UI Design")).toBeInTheDocument();
    expect(screen.getByText("Project Lead: Mohamed")).toBeInTheDocument();
    expect(screen.getByText("Target Date: Nov. 2026")).toBeInTheDocument();

    const summary = screen.getByRole("region", { name: "Project summary" });
    expect(within(summary).getByText("7")).toBeInTheDocument();
    expect(within(summary).getByText("12")).toBeInTheDocument();
    expect(within(summary).getByText("5")).toBeInTheDocument();
    expect(within(summary).getByRole("progressbar", { name: "Project progress" })).toHaveAttribute(
      "aria-valuenow",
      "68"
    );

    expect(screen.getByRole("link", { name: "Files" })).toHaveAttribute("href", "/docs");
    expect(screen.getByRole("link", { name: /Add Task/i })).toHaveAttribute(
      "href",
      "/leadership/tasks/new"
    );
  });

  it("renders goals, milestones, timeline, and key details", () => {
    render(<ProjectDetailsScreen project={project} />);

    expect(screen.getByLabelText("Finalize project scope & MVP")).toBeChecked();
    expect(screen.getByLabelText("Prepare for MVP release")).not.toBeChecked();
    expect(
      screen.getByRole("progressbar", { name: "Prototype & Testing progress" })
    ).toHaveAttribute("aria-valuenow", "60");
    expect(screen.getByText("Aug. 2026")).toBeInTheDocument();
    expect(screen.getByText("Product (MVP)")).toBeInTheDocument();
  });

  it("toggles a project goal", () => {
    render(<ProjectDetailsScreen project={project} />);
    const goal = screen.getByLabelText("Prepare for MVP release");

    fireEvent.click(goal);
    expect(goal).toBeChecked();
  });
});
