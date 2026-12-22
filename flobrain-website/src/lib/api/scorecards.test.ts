import { beforeEach, describe, expect, it, vi } from "vitest";

const { get, put, post } = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn(), post: vi.fn() }));
vi.mock("../axios", () => ({ apiClient: { get, put, post } }));
const { downloadFile } = vi.hoisted(() => ({ downloadFile: vi.fn() }));
vi.mock("./common", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./common")>()),
  downloadFile,
}));

import {
  averageRating,
  downloadScorecardPdf,
  fetchScorecard,
  fetchScorecards,
  levelFor,
  saveScorecardDraft,
  scorecardKeys,
  scorecardMissing,
  submitScorecard,
  type ScorecardPayload,
  type TrackedMetricApi,
} from "./scorecards";

const EMPTY: ScorecardPayload = { ratings: {}, comments: {}, decisions: {}, strengths: "", focus: "" };

beforeEach(() => {
  get.mockReset().mockResolvedValue({ data: { ok: true } });
  put.mockReset().mockResolvedValue({ data: { saved: true } });
  post.mockReset().mockResolvedValue({ data: { submitted: true } });
  downloadFile.mockReset().mockResolvedValue(undefined);
});

describe("scorecard requests", () => {
  it("lists the current week without params and a past week with ?week=", async () => {
    await fetchScorecards();
    expect(get).toHaveBeenLastCalledWith("/api/scorecards/", { params: {} });
    await fetchScorecards("2026-12-07");
    expect(get).toHaveBeenLastCalledWith("/api/scorecards/", { params: { week: "2026-12-07" } });
  });

  it("reads, saves and submits one scorecard with team_id and week", async () => {
    const ref = { internId: "abc-123", teamId: 4, week: "2026-12-07" };
    const params = { params: { week: "2026-12-07", team_id: "4" } };

    expect(await fetchScorecard(ref)).toEqual({ ok: true });
    expect(get).toHaveBeenLastCalledWith("/api/scorecards/abc-123/", params);

    expect(await saveScorecardDraft(ref, EMPTY)).toEqual({ saved: true });
    expect(put).toHaveBeenLastCalledWith("/api/scorecards/abc-123/", EMPTY, params);

    expect(await submitScorecard(ref, EMPTY)).toEqual({ submitted: true });
    expect(post).toHaveBeenLastCalledWith("/api/scorecards/abc-123/submit/", EMPTY, params);
  });

  it("downloads the PDF through the authenticated downloader", async () => {
    await downloadScorecardPdf({ internId: "abc", teamId: null });
    expect(downloadFile).toHaveBeenCalledWith("/api/scorecards/abc/pdf/", "scorecard.pdf", {});
  });

  it("keys lists and details by week", () => {
    expect(scorecardKeys.list()).toEqual(["scorecards", "list", "current"]);
    expect(scorecardKeys.detail({ internId: "a", teamId: 2 })).toEqual(["scorecards", "detail", "a", 2, "current"]);
  });
});

describe("scoring helpers (mirror the backend)", () => {
  it("averages 1–4 ratings and skips not-observed", () => {
    expect(averageRating([])).toBeNull();
    expect(averageRating(["no", undefined])).toBeNull();
    expect(averageRating(["3", "4", "no"])).toBe(3.5);
    expect(averageRating(["1", "2", "2"])).toBe(1.67);
  });

  it("maps overall scores to levels", () => {
    expect(levelFor(null)).toBeNull();
    expect(levelFor(3.5)).toBe("Exceeding");
    expect(levelFor(2.5)).toBe("Meeting");
    expect(levelFor(1.5)).toBe("Developing");
    expect(levelFor(1.49)).toBe("Needs support");
  });

  it("lists what is missing before submit", () => {
    const tracked: TrackedMetricApi[] = [
      { id: "hours", metric: "Hours", source: "x", value: "3h", decision: null },
      { id: "reviews", metric: "Reviews", source: "x", value: null, decision: null },
    ];
    const missing = scorecardMissing({ ...EMPTY, ratings: { quality: "4" }, comments: { quality: "  " } }, tracked);
    expect(missing.ratings).toHaveLength(6);
    expect(missing.comments).toEqual(["quality"]);
    expect(missing.decisions).toEqual(["hours"]);
    expect(missing.focus).toBe(true);

    const complete: ScorecardPayload = {
      ratings: {
        quality: "3",
        "team-goals": "3",
        initiative: "3",
        learning: "3",
        collaboration: "3",
        communication: "3",
        mentorship: "no",
      },
      comments: {},
      decisions: { hours: "flag" },
      strengths: "",
      focus: "Tests",
    };
    expect(scorecardMissing(complete, tracked)).toEqual({});
  });
});
