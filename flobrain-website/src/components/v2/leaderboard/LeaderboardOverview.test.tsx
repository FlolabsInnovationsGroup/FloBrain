import { render, screen, within } from "@testing-library/react";
import { usePathname } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { LeaderboardOverview } from "./LeaderboardOverview";
import { LEADERBOARD_OVERVIEW_DATA, type LeaderboardOverviewData } from "./mockData";

function renderLeaderboard(data: LeaderboardOverviewData = LEADERBOARD_OVERVIEW_DATA) {
  return render(<LeaderboardOverview data={data} />);
}

describe("LeaderboardOverview", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/leaderboard");
  });

  it("renders the header, six view tabs, and four stat cards", () => {
    renderLeaderboard();

    expect(
      screen.getByRole("heading", { level: 2, name: "Intern Leaderboard" })
    ).toBeInTheDocument();
    expect(screen.getByText("On track")).toBeInTheDocument();
    expect(screen.getByText("Team: UX Design")).toBeInTheDocument();
    expect(screen.getByText("As of Date: 12/8/2026")).toBeInTheDocument();

    const tabs = within(screen.getByRole("navigation", { name: "Leaderboard views" })).getAllByRole(
      "link"
    );
    expect(tabs.map((tab) => tab.textContent)).toEqual([
      "Overview",
      "Rankings",
      "Badges",
      "Challenges",
      "Flo-Cash",
      "Recognition",
    ]);
    expect(tabs[0]).toHaveAttribute("aria-current", "page");
    expect(tabs[0]).toHaveAttribute("href", "/leaderboard");
    expect(tabs[3]).toHaveAttribute("href", "/leaderboard/challenges");
    expect(tabs.slice(1).every((tab) => !tab.hasAttribute("aria-current"))).toBe(true);

    const stats = screen.getByRole("region", { name: "Leaderboard summary" });
    expect(within(stats).getByRole("heading", { name: "Points Rank" })).toBeInTheDocument();
    expect(within(stats).getByText("#4")).toBeInTheDocument();
    expect(within(stats).getByText("of 39 interns")).toBeInTheDocument();
    expect(within(stats).getByRole("heading", { name: "Engagement Points" })).toBeInTheDocument();
    expect(within(stats).getByText("3,960")).toBeInTheDocument();
    expect(within(stats).getByText("+320 this week")).toBeInTheDocument();
    expect(within(stats).getByRole("heading", { name: "Badges" })).toBeInTheDocument();
    expect(within(stats).getByText("6/10")).toBeInTheDocument();
    expect(within(stats).getByRole("heading", { name: "Internship Hours" })).toBeInTheDocument();
    expect(within(stats).getByText("26%")).toBeInTheDocument();
    expect(within(stats).getByText("128 of 500 hours")).toBeInTheDocument();
  });

  it("renders the tracked table with status icons, progress bars, and legend", () => {
    renderLeaderboard();

    const table = screen.getByRole("table", { name: "Tracked This Week" });
    const rowHeaders = within(table).getAllByRole("rowheader");
    expect(rowHeaders).toHaveLength(6);
    expect(rowHeaders[0]).toHaveTextContent("Hours logged");
    expect(rowHeaders[0]).toHaveTextContent("Lead confirmed");
    expect(rowHeaders[3]).toHaveTextContent("Meetings attended");
    expect(rowHeaders[3]).toHaveTextContent("Open, waiting on lead");
    expect(rowHeaders[5]).toHaveTextContent("Deliverables uploaded");
    expect(rowHeaders[5]).toHaveTextContent("Lead flagged a mistake");

    const progressBars = within(table).getAllByRole("progressbar");
    expect(progressBars).toHaveLength(6);
    expect(progressBars[0]).toHaveAttribute("aria-valuenow", "83");
    expect(progressBars[0]).toHaveAttribute("aria-valuetext", "12.5 / 15h");
    expect(progressBars[5]).toHaveAttribute("aria-valuenow", "67");

    expect(screen.getByText("Flo-Timer")).toBeInTheDocument();
    expect(screen.getByText("12.5 / 15h")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Green = lead confirmed. Amber = lead flagged a mistake (note sent). Open = waiting on lead."
      )
    ).toBeInTheDocument();
  });

  it("renders internship progress with six milestones and current state", () => {
    renderLeaderboard();

    expect(screen.getByRole("heading", { name: "Internship Progress" })).toBeInTheDocument();
    expect(screen.getByText("/ 500 hours logged")).toBeInTheDocument();
    expect(screen.getByText("2 of 6 milestones")).toBeInTheDocument();

    const timeline = screen.getByRole("list", { name: "Internship hour milestones" });
    const items = within(timeline).getAllByRole("listitem");
    expect(items).toHaveLength(6);
    expect(items[0]).toHaveTextContent("50h");
    expect(items[0]).toHaveAttribute("data-state", "complete");
    expect(items[2]).toHaveTextContent("200h");
    expect(items[2]).toHaveTextContent("Dec. 2026");
    expect(items[2]).toHaveAttribute("data-state", "current");
    expect(items[5]).toHaveAttribute("data-state", "upcoming");
    expect(screen.getByText(/20 focused hours can outweigh 40 quiet ones/)).toBeInTheDocument();
  });

  it("renders the podium in rank order and the engagement ranking table", () => {
    renderLeaderboard();

    expect(screen.getByRole("heading", { name: "Engagement Rankings" })).toBeInTheDocument();
    const podium = screen.getByRole("list", { name: "Top three interns" });
    const podiumItems = within(podium).getAllByRole("listitem");
    expect(podiumItems).toHaveLength(3);
    expect(podiumItems[0]).toHaveTextContent("Ceren");
    expect(podiumItems[0]).toHaveTextContent("4,820 pts");
    expect(podiumItems[0]).toHaveAttribute("data-rank", "1");
    expect(podiumItems[1]).toHaveTextContent("Dina");
    expect(podiumItems[2]).toHaveTextContent("Salih");

    const table = screen.getByRole("table", { name: "Engagement Rankings" });
    for (const header of ["Rank", "Intern", "Team", "Week", "Points"]) {
      expect(within(table).getByRole("columnheader", { name: header })).toBeInTheDocument();
    }

    const rowHeaders = within(table).getAllByRole("rowheader");
    expect(rowHeaders).toHaveLength(5);
    expect(rowHeaders[0]).toHaveTextContent("Claudia Lopez");
    expect(rowHeaders[1]).toHaveTextContent("Mohamed Abdelmohsen");
    expect(rowHeaders[4]).toHaveTextContent("Paula Reyes");

    const claudiaRow = within(table).getByRole("rowheader", { name: /Claudia Lopez YOU/ });
    const row = claudiaRow.closest("tr");
    expect(row).toHaveClass("lb-highlight-row");
    expect(within(row as HTMLTableRowElement).getByText("UX Design")).toBeInTheDocument();
    expect(within(row as HTMLTableRowElement).getByText("+320")).toBeInTheDocument();
    expect(within(row as HTMLTableRowElement).getByText("3,960")).toBeInTheDocument();

    expect(screen.getByRole("button", { name: "Show all 39 interns" })).toBeInTheDocument();
  });

  it("renders the lead review summary, rating dots, notes, and action", () => {
    renderLeaderboard();

    expect(screen.getByRole("heading", { name: "Lead Review" })).toBeInTheDocument();
    expect(screen.getByText("3.2")).toBeInTheDocument();
    expect(screen.getByText("/ 4 overall this week")).toBeInTheDocument();
    expect(screen.getByText("Plain average of 9 rated items · 1 not observed")).toBeInTheDocument();
    expect(screen.getByText("2.5 · 2.8 · 3.1")).toBeInTheDocument();
    expect(screen.getByText("trending up")).toBeInTheDocument();

    expect(screen.getByText("Quality of work")).toBeInTheDocument();
    expect(screen.getByText("Creativity")).toBeInTheDocument();
    expect(screen.getByText("Mentorship")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "0 of 4 rated" })).toBeInTheDocument();
    expect(screen.getAllByText("Standout")).toHaveLength(2);
    expect(screen.getByText("Not observed")).toBeInTheDocument();

    expect(
      screen.getByText("Clean handoffs all week, and the token naming idea was adopted.")
    ).toBeInTheDocument();
    expect(
      screen.getByText("Share work in progress at stand-up, not only finished pieces.")
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Score Guide" })).toBeInTheDocument();
  });

  it("renders every team ranking row with progress and a highlighted current team", () => {
    renderLeaderboard();

    const table = screen.getByRole("table", { name: "Team Rankings" });
    for (const header of [
      "Rank",
      "Team",
      "Project Milestones",
      "Avg per Intern",
      "Team Points",
    ]) {
      expect(within(table).getByRole("columnheader", { name: header })).toBeInTheDocument();
    }

    const rowHeaders = within(table).getAllByRole("rowheader");
    expect(rowHeaders).toHaveLength(7);
    expect(rowHeaders[0]).toHaveTextContent("Robotics 6 interns");
    expect(rowHeaders[6]).toHaveTextContent("Influencer 4 interns");

    const uxRowHeader = within(table).getByRole("rowheader", { name: /UX Design/ });
    const uxRow = uxRowHeader.closest("tr");
    expect(uxRow).toHaveClass("lb-highlight-row");
    expect(within(uxRow as HTMLTableRowElement).getByText("Your team")).toBeInTheDocument();
    expect(
      within(uxRow as HTMLTableRowElement).getByRole("progressbar", {
        name: "UX Design project milestones",
      })
    ).toHaveAttribute("aria-valuetext", "3 of 5");
    expect(within(uxRow as HTMLTableRowElement).getByText("16,750")).toBeInTheDocument();

    expect(
      screen.getByText(
        "Team points add up every member's engagement points. Lead scores and hours are never part of a team's rank."
      )
    ).toBeInTheDocument();
  });

  it("renders upcoming challenges and learning progress", () => {
    renderLeaderboard();

    expect(screen.getByRole("heading", { name: "Upcoming Challenges" })).toBeInTheDocument();
    for (const title of ["Research Sprint", "Perfect Attendance", "Checklist Clear"]) {
      expect(screen.getByText(title)).toBeInTheDocument();
    }
    expect(
      screen.getByRole("progressbar", { name: "Research Sprint progress" })
    ).toHaveAttribute("aria-valuenow", "60");
    expect(screen.getByText("ends this month")).toBeInTheDocument();

    expect(screen.getByRole("heading", { name: "Learning" })).toBeInTheDocument();
    expect(screen.getByText("128h")).toBeInTheDocument();
    expect(screen.getByText("3/8")).toBeInTheDocument();
    expect(screen.getByText("Intern Onboarding")).toBeInTheDocument();
    expect(screen.getByText("Prompt Engineering")).toBeInTheDocument();
    expect(screen.getByText("Accessibility Standards")).toBeInTheDocument();
  });

  it("renders six earned badges and four locked badges with progress", () => {
    renderLeaderboard();

    expect(screen.getByRole("region", { name: "Badges" })).toBeInTheDocument();
    expect(screen.getByText("Welcome Aboard")).toBeInTheDocument();
    expect(screen.getByText("Full Term")).toBeInTheDocument();
    expect(screen.getAllByText("Earned")).toHaveLength(6);

    const expertProgress = screen.getByRole("progressbar", {
      name: "Masterclass Expert progress",
    });
    expect(expertProgress).toHaveAttribute("aria-valuenow", "60");
    expect(expertProgress).toHaveAttribute("aria-valuetext", "3 of 5");
    expect(screen.getByRole("progressbar", { name: "Full Term progress" })).toHaveAttribute(
      "aria-valuetext",
      "128 of 500"
    );
    expect(screen.getByText("3 / 5")).toBeInTheDocument();
    expect(screen.getByText("128 / 500")).toBeInTheDocument();
  });

  it("renders FloCash rewards and the score guide", () => {
    renderLeaderboard();

    expect(screen.getByRole("heading", { name: "FloCash Rewards" })).toBeInTheDocument();
    expect(screen.getByText("1,240")).toBeInTheDocument();
    expect(screen.getByText("available FloCash")).toBeInTheDocument();
    expect(screen.getByText("Engagement points, 320 this week")).toBeInTheDocument();
    expect(screen.getByText("ƒ+320")).toBeInTheDocument();
    expect(screen.getByText("FloLabs Hoodie")).toBeInTheDocument();
    expect(screen.getByText("ƒ800")).toBeInTheDocument();
    expect(screen.getByText("FloBrain Mousepad")).toBeInTheDocument();

    expect(screen.getByRole("heading", { name: "Score Guide" })).toBeInTheDocument();
    expect(screen.getByText("Complete a checklist item")).toBeInTheDocument();
    expect(screen.getByText("Submit reflection brainwrite")).toBeInTheDocument();
    expect(screen.getByText("Finish a masterclass")).toBeInTheDocument();
  });

  it("renders peer recognition, peer nomination, and FloLabs commissions", () => {
    renderLeaderboard();

    expect(screen.getByRole("heading", { name: "Peer Recognition Wall" })).toBeInTheDocument();
    expect(screen.getByText("Ceren Genc")).toBeInTheDocument();
    expect(screen.getByText("Carried the Robotics sprint")).toBeInTheDocument();
    expect(screen.getByText("Nominated by Salih")).toBeInTheDocument();
    expect(screen.getByText("Mohamed A.")).toBeInTheDocument();
    expect(screen.getByText("Nominated by Meryll")).toBeInTheDocument();

    expect(screen.getByRole("heading", { name: "Peer Nomination" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Nominate a Teammate" })
    ).toBeInTheDocument();
    // The reward is a backend setting (off by default), so nothing is promised here.
    const nomination = screen.getByRole("region", { name: "Peer Nomination" });
    expect(nomination).toHaveTextContent("Recognise someone who went above and beyond.");
    expect(nomination).not.toHaveTextContent(/ƒ|earn|weekly challenge/i);

    expect(screen.getByRole("heading", { name: "FloLabs Commissions" })).toBeInTheDocument();
    expect(screen.getByText("Coming soon")).toBeInTheDocument();
    const commissionsTable = screen.getByRole("table", { name: "FloLabs Commissions" });
    expect(within(commissionsTable).getAllByRole("rowheader")).toHaveLength(5);
    expect(
      within(commissionsTable).getByRole("rowheader", { name: /Priya Nair/ })
    ).toBeInTheDocument();
    expect(within(commissionsTable).getAllByText("-")).toHaveLength(15);
  });

  it("keeps every interactive control focusable and supports alternate data", () => {
    const alternateData: LeaderboardOverviewData = {
      ...LEADERBOARD_OVERVIEW_DATA,
      intern: { ...LEADERBOARD_OVERVIEW_DATA.intern, name: "Test Intern", team: "Robotics" },
      engagement: { ...LEADERBOARD_OVERVIEW_DATA.engagement, showAllLabel: "Show all 10 interns" },
    };

    renderLeaderboard(alternateData);

    expect(screen.getAllByText("Test Intern").length).toBeGreaterThan(0);
    expect(screen.getByText("Team: Robotics")).toBeInTheDocument();

    // The six view tabs are links; the remaining controls are buttons.
    const tabLinks = within(
      screen.getByRole("navigation", { name: "Leaderboard views" })
    ).getAllByRole("link");
    expect(tabLinks).toHaveLength(6);
    for (const link of tabLinks) {
      link.focus();
      expect(link).toHaveFocus();
    }

    const buttons = screen.getAllByRole("button");
    expect(buttons).toHaveLength(3);
    for (const button of buttons) {
      expect(button).toHaveAttribute("type", "button");
      expect(button).not.toBeDisabled();
      expect(button).not.toHaveAttribute("tabindex", "-1");
      button.focus();
      expect(button).toHaveFocus();
    }
    expect(screen.getByRole("button", { name: "Show all 10 interns" })).toBeInTheDocument();
  });
});
