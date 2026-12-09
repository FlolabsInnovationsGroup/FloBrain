import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { InternDashboardScreen } from "./InternDashboardScreen";

describe("InternDashboardScreen", () => {
  it("shows the seven KPI tiles from the Cockpit design", () => {
    render(<InternDashboardScreen />);
    for (const label of [
      "Hours Year to Date",
      "Masterclasses assigned",
      "Tasks this week",
      "Tasks in Progress",
      "Upcoming Deadlines",
      "To-dos",
      "Blockers",
    ]) {
      expect(screen.getByRole("heading", { name: label })).toBeInTheDocument();
    }
    expect(screen.getByText("87/500")).toBeInTheDocument();
    expect(screen.getByText("7/10")).toBeInTheDocument();
  });

  it("lists up to five tasks with deadlines and totals the hours", () => {
    render(<InternDashboardScreen />);
    const table = screen.getByRole("table");
    expect(within(table).getByRole("columnheader", { name: "Deadline" })).toBeInTheDocument();
    expect(within(table).getAllByRole("row")).toHaveLength(7);
    expect(within(table).getByText("In 1 day")).toBeInTheDocument();
    expect(within(table).getByText("18 h")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View all in Tasks" })).toHaveAttribute(
      "href",
      "/tasks"
    );
  });

  it("splits internship hours and shows learning progress bars", () => {
    render(<InternDashboardScreen />);
    expect(screen.getByRole("progressbar", { name: "Internship Hours" })).toHaveAttribute(
      "aria-valuenow",
      "87"
    );
    expect(screen.getByText("87 of 500 hours · 17%")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Masterclasses" })).toHaveAttribute(
      "aria-valuenow",
      "3"
    );
  });

  it("shows the Team Lead with a message shortcut", () => {
    render(<InternDashboardScreen />);
    expect(screen.getByText("Jordan Reyes")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Message Jordan Reyes" })).toHaveAttribute(
      "href",
      "/chats"
    );
  });

  it("renders the new member empty state", () => {
    render(<InternDashboardScreen state="empty" />);
    expect(screen.getByText("No tasks assigned yet")).toBeInTheDocument();
    expect(screen.getByText("Not on a team yet")).toBeInTheDocument();
    expect(screen.getByText("Nothing on your calendar today")).toBeInTheDocument();
    expect(screen.getByText("0/500")).toBeInTheDocument();
  });

  it("renders the loading state", () => {
    render(<InternDashboardScreen state="loading" />);
    expect(screen.getByLabelText("Loading your dashboard")).toHaveAttribute("aria-busy", "true");
  });
});
