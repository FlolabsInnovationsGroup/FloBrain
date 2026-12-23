import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { fetchUpcomingDeadlines } from "@/lib/api/projects";
import { renderWithProviders } from "@/test/render";
import DeadlinesMilestones from "./DeadlinesMilestones";

vi.mock("@/lib/api/projects", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/projects")>();
  return { ...actual, fetchUpcomingDeadlines: vi.fn() };
});

beforeEach(() => {
  vi.mocked(fetchUpcomingDeadlines).mockReset();
});

describe("DeadlinesMilestones", () => {
  it("renders the rows it is given without fetching", () => {
    render(
      <DeadlinesMilestones
        milestones={[{ id: 1, projectName: "A", type: "Deadline", team: "T", targetDate: "Jan 1, 2027" }]}
      />
    );
    expect(screen.getByText("A")).toBeInTheDocument();
    expect(fetchUpcomingDeadlines).not.toHaveBeenCalled();
  });

  it("loads real milestones and deadlines when no rows are given", async () => {
    vi.mocked(fetchUpcomingDeadlines).mockResolvedValue([
      {
        id: "milestone-8",
        projectId: 1,
        projectName: "FloHealth",
        label: "Beta",
        type: "Milestone",
        team: "Design",
        targetDate: "2027-01-10",
      },
    ]);
    renderWithProviders(<DeadlinesMilestones showViewAll />);
    expect(await screen.findByText("FloHealth: Beta")).toBeInTheDocument();
    expect(screen.getByText("Jan 10, 2027")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View all projects" })).toHaveAttribute(
      "href",
      "/leadership/projects"
    );
  });

  it("shows empty and error rows", async () => {
    vi.mocked(fetchUpcomingDeadlines).mockResolvedValue([]);
    const { unmount } = renderWithProviders(<DeadlinesMilestones />);
    expect(await screen.findByText("No upcoming deadlines or milestones.")).toBeInTheDocument();
    unmount();

    vi.mocked(fetchUpcomingDeadlines).mockRejectedValue(new Error("down"));
    renderWithProviders(<DeadlinesMilestones />);
    expect(await screen.findByText("Couldn't load deadlines.")).toBeInTheDocument();
  });
});
