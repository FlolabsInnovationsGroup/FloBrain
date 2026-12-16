import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { getMockMyTask } from "./mockMyTasks";
import { MyTaskDetailsScreen } from "./MyTaskDetailsScreen";

function task(id: string) {
  const match = getMockMyTask(id);
  if (!match) throw new Error(`Missing mock task ${id}`);
  return match;
}

describe("MyTaskDetailsScreen", () => {
  it("shows the task header, intern pill, breadcrumb and current step", () => {
    render(<MyTaskDetailsScreen task={task("my-task-1")} />);

    expect(
      screen.getByRole("heading", { name: "Update Product Structure and Web Experience" })
    ).toBeInTheDocument();
    expect(screen.getByText("INTERN VIEW")).toBeInTheDocument();
    expect(screen.getAllByText("FloHealth").length).toBeGreaterThan(0);
    expect(screen.getByText("Task details")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Back to Tasks/i })).toHaveAttribute("href", "/tasks");
    expect(
      within(screen.getByRole("listitem", { current: "step" })).getByText("In progress")
    ).toBeInTheDocument();
    expect(screen.getByText("Ready to submit · 3 of 3 checks complete")).toBeInTheDocument();
  });

  it("submits work for review from the in-progress form", () => {
    render(<MyTaskDetailsScreen task={task("my-task-1")} />);

    expect(screen.getByRole("heading", { name: "Submit your work" })).toBeInTheDocument();
    expect(screen.getByLabelText(/Deliverable link/i)).toHaveValue(
      "Product structure & web experience · Figma"
    );
    expect(screen.getByLabelText(/^Summary/)).toHaveValue(
      "Updated the product structure, navigation, and responsive web layouts.\nThe design includes a handoff and notes for development."
    );
    expect(screen.getByText("Before you submit")).toBeInTheDocument();
    expect(screen.getByText("Desktop and mobile layouts included")).toBeInTheDocument();

    fireEvent.submit(document.querySelector("form") as HTMLFormElement);

    expect(screen.getByRole("heading", { name: "Your submission" })).toBeInTheDocument();
    expect(screen.getByText("Product structure & web experience")).toBeInTheDocument();
    expect(screen.getByText("Figma design link · Version 1")).toBeInTheDocument();
    expect(screen.getByText("What happens next")).toBeInTheDocument();
    expect(screen.getByText("Waiting for UX/UI Design lead")).toBeInTheDocument();
    expect(
      screen.getByText("Submitted successfully · Your lead has been notified")
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Edit submission" })).toBeInTheDocument();
  });

  it("shows feedback, the previous submission and the next step when changes are requested", () => {
    render(<MyTaskDetailsScreen task={task("my-task-3")} />);

    expect(screen.getByRole("heading", { name: "Feedback from your lead" })).toBeInTheDocument();
    expect(
      screen.getByText("Please resolve these two points before resubmitting:")
    ).toBeInTheDocument();
    expect(screen.getByText("Add usage examples for the new spacing tokens.")).toBeInTheDocument();
    expect(screen.getByText("Your previous submission")).toBeInTheDocument();
    expect(screen.getByText("Design system handoff notes")).toBeInTheDocument();
    expect(screen.getByText("Next step")).toBeInTheDocument();
    expect(
      screen.getByText("Task stays open until your lead approves the updated work.")
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Edit & resubmit/i }));

    expect(screen.getByRole("heading", { name: "Update your submission" })).toBeInTheDocument();
    expect(screen.getByLabelText(/Deliverable link/i)).toHaveValue("Design system handoff notes");
    expect(screen.getByRole("button", { name: /Resubmit for review/i })).toBeInTheDocument();
  });

  it("shows accepted deliverables and the review outcome when approved", () => {
    render(<MyTaskDetailsScreen task={task("my-task-5")} />);

    expect(screen.getByRole("heading", { name: "Accepted deliverables" })).toBeInTheDocument();
    expect(screen.getByText("Review outcome")).toBeInTheDocument();
    expect(screen.getByText("All acceptance criteria met")).toBeInTheDocument();
    expect(screen.getByText(/The updated scope and demo checklist are clear/i)).toBeInTheDocument();
    expect(screen.getByText("No further action is needed.")).toBeInTheDocument();
    expect(screen.getByText("Completed Nov 22, 2026 · 3:30 PM")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Back to My Tasks/i })).toHaveAttribute(
      "href",
      "/tasks"
    );
    expect(screen.getByRole("link", { name: /Sprint scope & demo checklist/i })).toHaveAttribute(
      "href",
      "https://robo-sprint-scope.notion.site"
    );
    expect(
      within(screen.getByRole("listitem", { current: "step" })).getByText("Done")
    ).toBeInTheDocument();
  });

  it("lets the intern edit a submission that is still in review", () => {
    render(<MyTaskDetailsScreen task={task("my-task-2")} />);

    expect(screen.getByRole("heading", { name: "Your submission" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Edit submission" }));

    expect(screen.getByRole("heading", { name: "Edit your submission" })).toBeInTheDocument();
    expect(screen.getByLabelText(/Deliverable link/i)).toHaveValue("Caretaker onboarding flow");
    expect(screen.getByRole("button", { name: "Cancel" })).toBeInTheDocument();
  });
});
