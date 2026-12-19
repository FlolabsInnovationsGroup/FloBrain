import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { beforeEach, describe, it, expect, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import { ScorecardOverview } from "./ScorecardOverview";
import {
  downloadScorecardPdf,
  fetchScorecard,
  fetchScorecards,
  saveScorecardDraft,
  submitScorecard,
  type ScorecardDetailApi,
  type ScorecardListApi,
  type ScorecardPayload,
  type ScorecardRef,
} from "@/lib/api/scorecards";

vi.mock("@/lib/api/scorecards", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/scorecards")>();
  return {
    ...actual,
    fetchScorecards: vi.fn(),
    fetchScorecard: vi.fn(),
    saveScorecardDraft: vi.fn(),
    submitScorecard: vi.fn(),
    downloadScorecardPdf: vi.fn(),
  };
});

const WEEK = { start: "2026-12-14", end: "2026-12-20", label: "Dec 14 – Dec 20, 2026" };
const PREV_WEEK = { start: "2026-12-07", end: "2026-12-13", label: "Dec 7 – Dec 13, 2026" };

function list(week = WEEK): ScorecardListApi {
  return {
    week,
    stats: { interns_to_score: 2, submitted: 1, drafts: 0, flags_raised: 1 },
    interns: [
      { id: "u-claudia", name: "Claudia Lopez", department: "Design", team_id: 1, status: "Not started", hours: 38, rank: null },
      { id: "u-maya", name: "Maya Patel", department: "AI & Data", team_id: 2, status: "Submitted", hours: 41, rank: 2 },
    ],
  };
}

function detail(internId: string, overrides: Partial<ScorecardDetailApi> = {}): ScorecardDetailApi {
  return {
    intern: { id: internId, name: internId, department: "Design" },
    team_id: 1,
    week: WEEK,
    status: "Not started",
    hours: 38,
    rank: null,
    tracked: [
      { id: "deliverables", metric: "Deliverables shipped", source: "FloBrain", value: "4", decision: null },
      { id: "hours", metric: "Hours logged", source: "Time tracker", value: "38h", decision: null },
      { id: "reviews", metric: "Code reviews", source: "GitHub", value: null, decision: null, note: "not connected" },
    ],
    ratings: {},
    comments: {},
    strengths: "",
    focus: "",
    summary: {
      overall: null,
      sections: { work: null, growth: null, people: null },
      level: null,
      delta_vs_last: null,
      trend: [
        { week_start: "2026-12-07", overall: 2.5 },
        { week_start: "2026-12-14", overall: null },
      ],
    },
    submitted_at: null,
    updated_at: null,
    ...overrides,
  };
}

const FULL_RATINGS: ScorecardPayload["ratings"] = {
  quality: "3",
  "team-goals": "3",
  initiative: "3",
  learning: "2",
  collaboration: "3",
  communication: "3",
  mentorship: "no",
};

beforeEach(() => {
  vi.mocked(fetchScorecards).mockReset().mockImplementation((week?: string) =>
    Promise.resolve(week ? list(PREV_WEEK) : list())
  );
  vi.mocked(fetchScorecard)
    .mockReset()
    .mockImplementation((ref: ScorecardRef) =>
      Promise.resolve(
        ref.internId === "u-maya"
          ? detail("u-maya", {
              status: "Submitted",
              ratings: FULL_RATINGS,
              focus: "Ship it",
              submitted_at: "2026-12-16T10:00:00Z",
              summary: {
                overall: 2.83,
                sections: { work: 3, growth: 2.5, people: 3 },
                level: "Meeting",
                delta_vs_last: 0.33,
                trend: [{ week_start: "2026-12-14", overall: 2.83 }],
              },
            })
          : detail(ref.internId)
      )
    );
  vi.mocked(saveScorecardDraft).mockReset();
  vi.mocked(submitScorecard).mockReset();
  vi.mocked(downloadScorecardPdf).mockReset().mockResolvedValue();
});

async function renderLoaded() {
  renderWithProviders(<ScorecardOverview />);
  await screen.findByRole("heading", { name: "Tracked this week" });
}

describe("ScorecardOverview", () => {
  it("renders the selected intern header, week label, stats and actions from the API", async () => {
    await renderLoaded();

    expect(screen.getByRole("heading", { name: "Claudia Lopez" })).toBeInTheDocument();
    expect(screen.getByText("38 hours")).toBeInTheDocument();
    expect(screen.getByText("Not ranked yet")).toBeInTheDocument();
    expect(screen.getByText("Dec 14 – Dec 20, 2026")).toBeInTheDocument();
    for (const label of ["Interns to Score", "Submitted", "Drafts", "Flags Raised"]) {
      expect(screen.getByRole("heading", { name: label })).toBeInTheDocument();
    }
    expect(screen.getByRole("link", { name: /add interns/i })).toHaveAttribute("href", "/leadership/teams");
    expect(screen.getByRole("button", { name: /export pdf/i })).toBeEnabled();
    expect(fetchScorecard).toHaveBeenCalledWith({ internId: "u-claudia", teamId: 1, week: undefined });
  });

  it("shows a friendly no-permission state on 403", async () => {
    vi.mocked(fetchScorecards).mockRejectedValue(
      new AxiosError("Forbidden", "ERR", undefined, undefined, {
        status: 403,
        statusText: "",
        headers: {},
        config: { headers: new AxiosHeaders() },
        data: { detail: "Scorecards are only available to team leads." },
      })
    );
    renderWithProviders(<ScorecardOverview />);

    expect(await screen.findByText("Team leads only")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Tracked this week" })).not.toBeInTheDocument();
  });

  it("renders tracked rows with confirm/flag only for connected metrics", async () => {
    await renderLoaded();

    expect(screen.getAllByRole("button", { name: "Confirm" })).toHaveLength(2);
    expect(screen.getAllByRole("button", { name: "Flag" })).toHaveLength(2);
    expect(screen.getByText("not connected")).toBeInTheDocument();

    const confirm = screen.getAllByRole("button", { name: "Confirm" })[0];
    fireEvent.click(confirm);
    expect(confirm).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(confirm);
    expect(confirm).toHaveAttribute("aria-pressed", "false");
  });

  it("renders every rating block with the five allowed values", async () => {
    await renderLoaded();

    const quality = screen.getByRole("group", { name: "Is the work accurate, complete and ready to use?" });
    expect(within(quality).getAllByRole("radio").map((r) => (r as HTMLInputElement).value)).toEqual([
      "1",
      "2",
      "3",
      "4",
      "no",
    ]);
    expect(screen.getAllByRole("radio")).toHaveLength(35);
    expect(screen.getByRole("heading", { name: "People" })).toBeInTheDocument();
  });

  it("updates the live overall score while rating", async () => {
    await renderLoaded();

    const quality = screen.getByRole("group", { name: "Is the work accurate, complete and ready to use?" });
    fireEvent.click(within(quality).getByRole("radio", { name: /Ready to Deliver/ }));
    const summary = screen.getByRole("region", { name: "Summary" });
    // Overall and the Work section are both 4/4.
    expect(within(summary).getAllByText("4/4")).toHaveLength(2);
    expect(within(summary).getByText(/Exceeding/)).toBeInTheDocument();
  });

  it("saves a draft with the full payload", async () => {
    vi.mocked(saveScorecardDraft).mockImplementation((ref, body) =>
      Promise.resolve(detail(ref.internId, { status: "Draft", ratings: body.ratings, focus: body.focus }))
    );
    await renderLoaded();

    const quality = screen.getByRole("group", { name: "Is the work accurate, complete and ready to use?" });
    fireEvent.click(within(quality).getByRole("radio", { name: /Ready for Review/ }));
    fireEvent.change(screen.getByRole("textbox", { name: "Focus for next week (required)" }), {
      target: { value: "Tests" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save Draft" }));

    expect(await screen.findByText("Draft saved.")).toBeInTheDocument();
    expect(saveScorecardDraft).toHaveBeenCalledWith(
      { internId: "u-claudia", teamId: 1, week: undefined },
      { ratings: { quality: "3" }, comments: {}, decisions: {}, strengths: "", focus: "Tests" }
    );
  });

  it("blocks submit until everything required is filled, without calling the API", async () => {
    await renderLoaded();

    fireEvent.click(screen.getByRole("button", { name: "Submit Scorecard" }));

    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Rate:");
    expect(alert).toHaveTextContent("Confirm or flag: Deliverables shipped, Hours logged");
    expect(alert).toHaveTextContent("Add a focus for next week");
    expect(screen.queryByRole("group", { name: "Confirm submit" })).not.toBeInTheDocument();
    expect(submitScorecard).not.toHaveBeenCalled();
  });

  it("asks for confirmation, submits, then becomes read-only", async () => {
    vi.mocked(fetchScorecard).mockImplementation((ref) =>
      Promise.resolve(
        detail(ref.internId, {
          status: "Draft",
          ratings: FULL_RATINGS,
          focus: "Ship it",
          tracked: detail(ref.internId).tracked.map((row) => ({
            ...row,
            decision: row.value === null ? null : "confirm",
          })),
        })
      )
    );
    vi.mocked(submitScorecard).mockImplementation((ref, body) =>
      Promise.resolve(
        detail(ref.internId, {
          status: "Submitted",
          ratings: body.ratings,
          focus: body.focus,
          submitted_at: "2026-12-18T10:00:00Z",
        })
      )
    );
    await renderLoaded();

    fireEvent.click(screen.getByRole("button", { name: "Submit Scorecard" }));
    const confirm = screen.getByRole("group", { name: "Confirm submit" });
    expect(submitScorecard).not.toHaveBeenCalled();

    fireEvent.click(within(confirm).getByRole("button", { name: "Yes, submit" }));

    expect(await screen.findByText(/This scorecard is read-only/)).toBeInTheDocument();
    expect(submitScorecard).toHaveBeenCalledWith(
      { internId: "u-claudia", teamId: 1, week: undefined },
      expect.objectContaining({ ratings: FULL_RATINGS, focus: "Ship it", decisions: { deliverables: "confirm", hours: "confirm" } })
    );
    expect(screen.queryByRole("button", { name: "Submit Scorecard" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save Draft" })).not.toBeInTheDocument();
    for (const radio of screen.getAllByRole("radio")) expect(radio).toBeDisabled();
    expect(screen.getByRole("textbox", { name: "Focus for next week (required)" })).toBeDisabled();
  });

  it("shows a submitted scorecard read-only with its stored score", async () => {
    await renderLoaded();

    fireEvent.click(screen.getByRole("button", { name: /Maya Patel/ }));
    expect(await screen.findByText(/This scorecard is read-only/)).toBeInTheDocument();
    expect(screen.getByText("Rank #2 in points")).toBeInTheDocument();
    const summary = screen.getByRole("region", { name: "Summary" });
    expect(within(summary).getByText("2.83/4")).toBeInTheDocument();
    for (const button of screen.getAllByRole("button", { name: "Confirm" })) expect(button).toBeDisabled();
  });

  it("moves to the previous week and back", async () => {
    await renderLoaded();

    fireEvent.click(screen.getByRole("button", { name: /previous week/i }));
    expect(await screen.findByText("Dec 7 – Dec 13, 2026")).toBeInTheDocument();
    expect(fetchScorecards).toHaveBeenLastCalledWith("2026-12-07");

    fireEvent.click(screen.getByRole("button", { name: /next week/i }));
    expect(await screen.findByText("Dec 14 – Dec 20, 2026")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /next week/i })).not.toBeInTheDocument();
  });

  it("exports the selected intern's scorecard as PDF", async () => {
    await renderLoaded();

    fireEvent.click(screen.getByRole("button", { name: /export pdf/i }));
    await waitFor(() =>
      expect(downloadScorecardPdf).toHaveBeenCalledWith(
        { internId: "u-claudia", teamId: 1, week: undefined },
        "scorecard-2026-12-14.pdf"
      )
    );
  });
});
