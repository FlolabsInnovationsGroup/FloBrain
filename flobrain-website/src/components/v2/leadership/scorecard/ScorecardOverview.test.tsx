import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { ScorecardOverview } from "./ScorecardOverview";

describe("ScorecardOverview", () => {
  it("renders the intern header, week range, and actions", () => {
    render(<ScorecardOverview />);

    expect(screen.getByRole("heading", { name: "Claudia Lopez" })).toBeInTheDocument();
    expect(screen.getByText("38 hours")).toBeInTheDocument();
    expect(screen.getByText("Rank #4 in points")).toBeInTheDocument();
    expect(screen.getByText("Dec 1 – Dec 7, 2026")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /previous week/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /export pdf/i })).toBeInTheDocument();
  });

  it("renders the four stat cards", () => {
    render(<ScorecardOverview />);

    for (const label of ["Interns to Score", "Submitted", "Drafts", "Flags Raised"]) {
      expect(screen.getByRole("heading", { name: label })).toBeInTheDocument();
    }
  });

  it("renders the add interns action and status label instead of the interns heading", () => {
    render(<ScorecardOverview />);

    expect(screen.getByRole("button", { name: /add interns/i })).toBeInTheDocument();
    expect(screen.getByText("STATUS")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Interns" })).not.toBeInTheDocument();
  });

  it("highlights the selected intern and updates the header", () => {
    render(<ScorecardOverview />);

    const claudia = screen.getByRole("button", { name: /Claudia Lopez/ });
    const maya = screen.getByRole("button", { name: /Maya Patel/ });

    expect(claudia).toHaveAttribute("aria-current", "true");
    expect(maya).not.toHaveAttribute("aria-current");

    fireEvent.click(maya);

    expect(maya).toHaveAttribute("aria-current", "true");
    expect(claudia).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("heading", { name: "Maya Patel" })).toBeInTheDocument();
    expect(screen.getByText("41 hours")).toBeInTheDocument();
    expect(screen.getByText("Rank #2 in points")).toBeInTheDocument();
  });

  it("renders the tracked table with six confirm and flag rows", () => {
    render(<ScorecardOverview />);

    expect(screen.getByRole("heading", { name: "Tracked this week" })).toBeInTheDocument();
    for (const heading of ["Metric", "Source", "Value", "Confirm/Flag"]) {
      expect(screen.getByRole("columnheader", { name: heading })).toBeInTheDocument();
    }

    expect(screen.getAllByRole("button", { name: "Confirm" })).toHaveLength(6);
    expect(screen.getAllByRole("button", { name: "Flag" })).toHaveLength(6);
  });

  it("marks a row confirmed when its Confirm button is clicked", () => {
    render(<ScorecardOverview />);

    const confirm = screen.getAllByRole("button", { name: "Confirm" })[0];
    expect(confirm).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(confirm);
    expect(confirm).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(confirm);
    expect(confirm).toHaveAttribute("aria-pressed", "false");
  });

  it("renders both Work rating blocks with titles, questions, and options", () => {
    render(<ScorecardOverview />);

    expect(screen.getByRole("heading", { name: "Work" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Quality of Work & deliverable Readiness" })
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Contribution to Team Goals" })).toBeInTheDocument();

    const quality = screen.getByRole("group", {
      name: "Is the work accurate, complete and ready to use?",
    });
    expect(within(quality).getAllByRole("radio")).toHaveLength(5);
    expect(within(quality).getByText("Developing Quality")).toBeInTheDocument();
    expect(within(quality).getByText("Ready to Deliver")).toBeInTheDocument();
    expect(
      within(quality).getByText("Work is complete and requires only minor tweaks.")
    ).toBeInTheDocument();
    expect(within(quality).getByText("Not observed")).toBeInTheDocument();

    const team = screen.getByRole("group", {
      name: "Did their work move the team's project forward?",
    });
    expect(within(team).getAllByRole("radio")).toHaveLength(5);
    expect(within(team).getByText("Significant Impact")).toBeInTheDocument();
  });

  it("renders the Growth section with its blocks", () => {
    render(<ScorecardOverview />);

    expect(screen.getByRole("heading", { name: "Growth" })).toBeInTheDocument();

    const initiative = screen.getByRole("group", {
      name: "Do they find the next thing to do?",
    });
    expect(within(initiative).getAllByRole("radio")).toHaveLength(5);
    expect(within(initiative).getByText("Responds to Direction")).toBeInTheDocument();
    expect(within(initiative).getByText("Proactive Contributor")).toBeInTheDocument();
    expect(
      within(initiative).getByText("Completes assigned work and follows established priorities.")
    ).toBeInTheDocument();

    const learning = screen.getByRole("group", {
      name: "Compared with their last scorecard",
    });
    expect(within(learning).getAllByRole("radio")).toHaveLength(5);
    expect(within(learning).getByText("Needs Improvement")).toBeInTheDocument();
    expect(within(learning).getByText("Advanced")).toBeInTheDocument();
  });

  it("renders the People section with its blocks", () => {
    render(<ScorecardOverview />);

    expect(screen.getByRole("heading", { name: "People" })).toBeInTheDocument();
    expect(screen.getByText("avg #")).toBeInTheDocument();

    const collaboration = screen.getByRole("group", {
      name: "How do they work with the team?",
    });
    expect(within(collaboration).getAllByRole("radio")).toHaveLength(5);
    expect(within(collaboration).getByText("Dependable Team Contributor")).toBeInTheDocument();
    expect(
      within(collaboration).getByText("Actively strengthens team collaboration and helps others.")
    ).toBeInTheDocument();
    expect(within(collaboration).getByText("Not observed")).toBeInTheDocument();

    const communication = screen.getByRole("group", {
      name: "Are their updates clear and on time?",
    });
    expect(within(communication).getAllByRole("radio")).toHaveLength(5);
    expect(
      within(communication).getByText("Updates others act on without follow-up")
    ).toBeInTheDocument();

    const mentorship = screen.getByRole("group", {
      name: "Do they help other interns learn?",
    });
    expect(within(mentorship).getAllByRole("radio")).toHaveLength(5);
    expect(
      within(mentorship).getByText("Teaches others; lifts the team's skills")
    ).toBeInTheDocument();
  });

  it("selects a rating and accepts a comment", () => {
    render(<ScorecardOverview />);

    const quality = screen.getByRole("group", {
      name: "Is the work accurate, complete and ready to use?",
    });
    const readyToDeliver = within(quality).getByRole("radio", { name: /Ready to Deliver/ });
    expect(readyToDeliver).not.toBeChecked();

    fireEvent.click(readyToDeliver);
    expect(readyToDeliver).toBeChecked();

    const comment = screen.getAllByRole("textbox", {
      name: "Example or comment (required for a 1 or a 4)",
    })[0];
    fireEvent.change(comment, { target: { value: "Great week." } });
    expect(comment).toHaveValue("Great week.");
  });

  it("renders the overall summary section with fields and actions", () => {
    render(<ScorecardOverview />);

    const summary = screen.getByRole("region", { name: "Summary" });

    expect(within(summary).getByText("Summary")).toBeInTheDocument();
    expect(within(summary).getByText("Overall this week")).toBeInTheDocument();
    for (const metric of ["Work", "Growth", "People"]) {
      expect(within(summary).getByText(metric)).toBeInTheDocument();
    }
    expect(within(summary).getByText("Trend: last 3 + this week")).toBeInTheDocument();

    const strengths = within(summary).getByRole("textbox", { name: "Strengths this week" });
    fireEvent.change(strengths, { target: { value: "Great communication." } });
    expect(strengths).toHaveValue("Great communication.");

    const focus = within(summary).getByRole("textbox", {
      name: "Focus for next week (required)",
    });
    fireEvent.change(focus, { target: { value: "Ship the design system." } });
    expect(focus).toHaveValue("Ship the design system.");

    expect(within(summary).getByRole("button", { name: "Save Draft" })).toBeInTheDocument();
    expect(within(summary).getByRole("button", { name: "Submit Scorecard" })).toBeInTheDocument();
    expect(within(summary).getByRole("button", { name: "How scoring works" })).toBeInTheDocument();
  });
});
