import { act, fireEvent, screen } from "@testing-library/react";
import { usePathname } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithProviders as render } from "@/test/render";
import { PageStructure } from "./PageStructure";

describe("PageStructure", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/leadership/teams");
  });

  it("highlights Lead Controls and the current leadership tab", () => {
    render(<PageStructure />);

    const leadControls = screen.getByRole("link", { name: "LEAD CONTROLS" });
    expect(leadControls).toHaveAttribute("aria-current", "page");
    expect(leadControls).toHaveAttribute("href", "/leadership/dashboard");
    expect(screen.getByRole("link", { name: "TEAMS" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "TEAM ACTIVITY" })).toHaveAttribute(
      "href",
      "/leadership/activity",
    );
    expect(document.querySelector("[data-slot='actions']")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Create Team" })).toHaveAttribute(
      "href",
      "/leadership/teams/new",
    );
    expect(screen.getByRole("link", { name: "Create Project" })).toHaveAttribute(
      "href",
      "/leadership/projects/new",
    );
    expect(screen.getByRole("link", { name: "Create Task" })).toHaveAttribute(
      "href",
      "/leadership/tasks/new",
    );
    expect(screen.getByPlaceholderText("Search by name")).toBeInTheDocument();
    expect(screen.getByText("Leadership")).toBeInTheDocument();
  });

  it("renders the top bar, sidebar sections and quick-tools rail", () => {
    render(<PageStructure />);

    expect(screen.getByRole("textbox", { name: "Search the portal" })).toBeInTheDocument();
    expect(screen.getByRole("timer")).toHaveTextContent("00:00:00");
    for (const label of ["INTERN DASHBOARD", "FLO-DOCS", "FLO-MEETINGS", "MASTERCLASS", "LEADERBOARD"]) {
      expect(screen.getByRole("link", { name: label })).toBeInTheDocument();
    }
    expect(screen.getByText("TOOLS")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Settings" })).toHaveAttribute("href", "/settings");
    expect(screen.getByRole("complementary", { name: "Quick tools" })).toBeInTheDocument();
  });

  it("runs the top bar timer", () => {
    vi.useFakeTimers();
    try {
      render(<PageStructure />);
      fireEvent.click(screen.getByRole("button", { name: "Start timer" }));
      act(() => {
        vi.advanceTimersByTime(3_000);
      });
      expect(screen.getByRole("timer")).toHaveTextContent("00:00:03");
      fireEvent.click(screen.getByRole("button", { name: "Stop timer" }));
      expect(screen.getByRole("timer")).toHaveTextContent("00:00:00");
    } finally {
      vi.useRealTimers();
    }
  });

  it("hides the leadership tabs outside leadership routes", () => {
    vi.mocked(usePathname).mockReturnValue("/docs");
    render(<PageStructure />);

    expect(screen.queryByRole("navigation", { name: "Leadership" })).not.toBeInTheDocument();
    expect(document.querySelector("[data-slot='actions']")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "FLO-DOCS" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByText("Flo-Docs")).toBeInTheDocument();
  });

  it("hides search on leadership pages that do not use it", () => {
    vi.mocked(usePathname).mockReturnValue("/leadership/projects");
    render(<PageStructure />);

    expect(screen.getByRole("link", { name: "Create Team" })).toBeInTheDocument();
    expect(screen.queryByPlaceholderText("Search by name")).not.toBeInTheDocument();
  });

  it("renders optional side panels as their own columns", () => {
    const { rerender } = render(
      <PageStructure leftPanel={<p>Left slot</p>} rightPanel={<p>Right slot</p>}>
        <p>Main slot</p>
      </PageStructure>,
    );

    expect(screen.getByText("Main slot")).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Left panel" })).toHaveTextContent("Left slot");
    expect(screen.getByRole("complementary", { name: "Right panel" })).toHaveTextContent("Right slot");

    rerender(<PageStructure>Main slot</PageStructure>);
    expect(document.querySelector("[data-slot='left-panel']")).not.toBeInTheDocument();
    expect(document.querySelector("[data-slot='right-panel']")).not.toBeInTheDocument();
  });

  it("widens the quick-tools rail with the toggle", () => {
    render(<PageStructure />);

    const rail = screen.getByRole("complementary", { name: "Quick tools" });
    fireEvent.click(screen.getByRole("button", { name: "Expand quick tools" }));
    expect(rail).toHaveAttribute("data-expanded", "true");
    expect(screen.getByRole("button", { name: "Collapse quick tools" })).toBeInTheDocument();
  });

  it("marks the create action link active on its route", () => {
    vi.mocked(usePathname).mockReturnValue("/leadership/projects/new");
    render(
      <PageStructure>
        <p>Main slot</p>
      </PageStructure>,
    );

    expect(screen.getByText("Main slot")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Create Project" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("link", { name: "Create Team" })).not.toHaveAttribute("aria-current");
    expect(screen.queryByPlaceholderText("Search by name")).not.toBeInTheDocument();
  });
});
