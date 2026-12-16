import { fireEvent, render, screen, within } from "@testing-library/react";
import { usePathname } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChallengesScreen } from "./ChallengesScreen";
import { CHALLENGES_DATA } from "./mockData";

function renderScreen() {
  return render(<ChallengesScreen data={CHALLENGES_DATA} />);
}

describe("ChallengesScreen", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/leaderboard/challenges");
  });

  it("marks the Challenges view tab as current", () => {
    renderScreen();

    const tabs = screen.getByRole("navigation", { name: "Leaderboard views" });
    expect(within(tabs).getByRole("link", { name: "Challenges" })).toHaveAttribute(
      "aria-current",
      "page"
    );
    expect(within(tabs).getByRole("link", { name: "Overview" })).not.toHaveAttribute(
      "aria-current"
    );
  });

  it("shows the active challenges with progress, bonus and deadline", () => {
    renderScreen();

    const list = screen.getByRole("list", { name: "Active challenges" });
    const cards = within(list).getAllByRole("article");
    expect(cards.map((card) => within(card).getByRole("heading").textContent)).toEqual([
      "Research Sprint",
      "Perfect Attendance",
      "Checklist Clear",
    ]);

    const sprint = cards[0];
    expect(within(sprint).getByText("+150")).toBeInTheDocument();
    expect(within(sprint).getByRole("progressbar", { name: "Research Sprint progress" })).toHaveAttribute(
      "aria-valuenow",
      "60"
    );
    expect(within(sprint).getByText("3 of 5")).toBeInTheDocument();
    expect(within(sprint).getByText(/Ends Fri, Dec\. 18/)).toBeInTheDocument();
    expect(within(sprint).getByText("2 days left")).toBeInTheDocument();
    expect(within(cards[1]).getByText("15 days left")).toBeInTheDocument();
  });

  it("filters by status with counts on each pill", () => {
    renderScreen();

    const filters = screen.getByRole("group", { name: "Filter challenges" });
    const active = within(filters).getByRole("button", { name: "Active 3" });
    const completed = within(filters).getByRole("button", { name: "Completed 2" });
    const upcoming = within(filters).getByRole("button", { name: "Coming next 2" });
    expect(active).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(completed);
    expect(completed).toHaveAttribute("aria-pressed", "true");
    expect(active).toHaveAttribute("aria-pressed", "false");
    const done = screen.getByRole("list", { name: "Completed challenges" });
    expect(within(done).getAllByRole("article")).toHaveLength(2);
    expect(within(done).getByText("Completed Nov. 7")).toBeInTheDocument();

    fireEvent.click(upcoming);
    const next = screen.getByRole("list", { name: "Upcoming challenges" });
    expect(within(next).getByText("Opens Mon, Jan. 4")).toBeInTheDocument();
  });

  it("shows an empty message when a filter has no challenges", () => {
    render(
      <ChallengesScreen
        data={{
          ...CHALLENGES_DATA,
          challenges: CHALLENGES_DATA.challenges.filter((c) => c.status !== "upcoming"),
        }}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "Coming next 0" }));
    expect(screen.getAllByText("No new challenges are scheduled yet.").length).toBeGreaterThan(0);
  });

  it("summarises the term in the Completed panel", () => {
    renderScreen();

    const panel = screen.getByRole("region", { name: "Completed" });
    expect(within(panel).getByText("Onboarding Week")).toBeInTheDocument();
    expect(within(panel).getByText("Meeting Streak")).toBeInTheDocument();

    const term = panel.querySelector("dl") as HTMLElement;
    expect(within(term).getByText("Bonus earned").nextElementSibling).toHaveTextContent("+250");
    expect(within(term).getByText("Win rate").nextElementSibling).toHaveTextContent("2 of 2");
    expect(
      within(term).getByText("Still possible this month").nextElementSibling
    ).toHaveTextContent("+450");
  });

  it("lists upcoming challenges as locked", () => {
    renderScreen();

    const panel = screen.getByRole("region", { name: "Coming Next" });
    expect(within(panel).getByText("starts Jan. 2027")).toBeInTheDocument();
    expect(within(panel).getByText("Mentor Month")).toHaveTextContent("Mentor Month (locked)");
    expect(within(panel).getByText("+250")).toBeInTheDocument();
    expect(within(panel).getByText("You'll get a notification when these open.")).toBeInTheDocument();
  });
});
