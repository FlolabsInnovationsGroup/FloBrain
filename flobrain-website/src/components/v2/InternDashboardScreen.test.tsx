import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { InternDashboardScreen } from "./InternDashboardScreen";

describe("InternDashboardScreen", () => {
  it("shows the six KPI tiles from the design", () => {
    render(<InternDashboardScreen />);
    for (const label of [
      "Hours Year to Date",
      "Masterclass'",
      "Tasks in Progress",
      "Upcoming Deadlines",
      "To-dos",
      "Blockers",
    ]) {
      expect(screen.getAllByText(label).length).toBeGreaterThan(0);
    }
    expect(screen.getByText("87/500")).toBeInTheDocument();
  });

  it("totals the time spent on tasks", () => {
    render(<InternDashboardScreen />);
    const table = screen.getByRole("table");
    expect(within(table).getByText("Total Hours:")).toBeInTheDocument();
    expect(within(table).getByText("22 h")).toBeInTheDocument();
  });

  it("exposes learning progress as progress bars", () => {
    render(<InternDashboardScreen />);
    expect(screen.getByRole("progressbar", { name: "Internship Hours" })).toHaveAttribute(
      "aria-valuenow",
      "17"
    );
  });

  it("renders the empty and loading states", () => {
    const { rerender } = render(<InternDashboardScreen state="empty" />);
    expect(screen.getByText("Welcome to your dashboard")).toBeInTheDocument();
    rerender(<InternDashboardScreen state="loading" />);
    expect(screen.getByLabelText("Loading your dashboard")).toHaveAttribute("aria-busy", "true");
  });
});
