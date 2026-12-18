import { beforeEach, describe, expect, it, vi } from "vitest";

const { get } = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("../axios", () => ({ apiClient: { get } }));

import {
  fetchActivity,
  fetchInternDashboard,
  fetchInternRows,
  fetchLeadershipSummary,
  leadershipKeys,
} from "./leadership";

beforeEach(() => {
  get.mockReset().mockResolvedValue({ data: { ok: true } });
});

describe("leadership requests", () => {
  it("reads the summary, optionally for one team", async () => {
    expect(await fetchLeadershipSummary()).toEqual({ ok: true });
    expect(get).toHaveBeenLastCalledWith("/api/leadership/summary/", { params: undefined });
    await fetchLeadershipSummary(3);
    expect(get).toHaveBeenLastCalledWith("/api/leadership/summary/", { params: { team_id: 3 } });
  });

  it("reads the intern dashboard and intern rows", async () => {
    await fetchInternDashboard();
    expect(get).toHaveBeenLastCalledWith("/api/me/intern-dashboard/");
    await fetchInternRows();
    expect(get).toHaveBeenLastCalledWith("/api/interns/");
  });

  it("sends only the activity filters that are set", async () => {
    await fetchActivity({ from: "2026-12-01", to: "", user_id: undefined, team_id: 2, page: 1, page_size: 7 });
    expect(get).toHaveBeenLastCalledWith("/api/activity/", {
      params: { from: "2026-12-01", team_id: 2, page: 1, page_size: 7 },
    });
  });

  it("keys the summary per team", () => {
    expect(leadershipKeys.summary()).toEqual(["leadership", "summary", "all"]);
    expect(leadershipKeys.summary(5)).toEqual(["leadership", "summary", 5]);
  });
});
