import { AxiosError, AxiosHeaders } from "axios";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { get, post, del } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), del: vi.fn() }));
vi.mock("../axios", () => ({ apiClient: { get, post, delete: del } }));

import {
  addTeamMember,
  createTeam,
  fetchMyUserId,
  fetchTeam,
  fetchTeams,
  isTeamLead,
  removeTeamMember,
  teamsKeys,
} from "./teams";
import { v2Keys } from "../v2-api";
import { apiErrorMessage } from "./common";

function axiosError(status: number, data: unknown) {
  const headers = new AxiosHeaders();
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", { headers }, null, {
    status,
    statusText: "",
    data,
    headers,
    config: { headers },
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  get.mockResolvedValue({ data: [] });
  post.mockResolvedValue({ data: { id: 3 } });
  del.mockResolvedValue({ data: undefined });
});

describe("teams api", () => {
  it("shares query keys with v2Keys so dashboards refresh too", () => {
    expect(teamsKeys.all).toEqual(v2Keys.teams);
    expect(teamsKeys.detail(3)).toEqual(v2Keys.team(3));
  });

  it("lists, reads and creates teams", async () => {
    await fetchTeams();
    expect(get).toHaveBeenCalledWith("/api/teams/");
    await fetchTeam(3);
    expect(get).toHaveBeenLastCalledWith("/api/teams/3/");
    await createTeam({ name: "Design", department: "Eng", member_ids: ["u-1"] });
    expect(post).toHaveBeenCalledWith("/api/teams/", {
      name: "Design",
      department: "Eng",
      member_ids: ["u-1"],
    });
  });

  it("adds and removes members", async () => {
    await addTeamMember(3, { user_id: "u-2", role: "intern" });
    expect(post).toHaveBeenCalledWith("/api/teams/3/members/", { user_id: "u-2", role: "intern" });
    await removeTeamMember(3, "u-2");
    expect(del).toHaveBeenCalledWith("/api/teams/3/members/u-2/");
  });

  it("escapes ids in paths", async () => {
    await removeTeamMember("3", "../x");
    expect(del).toHaveBeenCalledWith("/api/teams/3/members/..%2Fx/");
  });

  it("reads my id from the profile", async () => {
    get.mockResolvedValue({ data: { id: "me-1", fullName: "Me" } });
    await expect(fetchMyUserId()).resolves.toBe("me-1");
    expect(get).toHaveBeenCalledWith("/api/profile/");
  });

  it("knows who leads a team", () => {
    const team = {
      members: [
        { id: 1, user_id: "a", user_name: "A", role: "lead" as const, joined_at: "" },
        { id: 2, user_id: "b", user_name: "B", role: "member" as const, joined_at: "" },
      ],
    };
    expect(isTeamLead(team, "a")).toBe(true);
    expect(isTeamLead(team, "b")).toBe(false);
    expect(isTeamLead(team, undefined)).toBe(false);
  });

  it("reads team errors in the standard shape", () => {
    expect(apiErrorMessage(axiosError(400, { name: ["Too long."] }))).toBe("Name: Too long.");
    expect(apiErrorMessage(axiosError(403, { detail: "Only team leads can add members" }))).toBe(
      "Only team leads can add members"
    );
    expect(apiErrorMessage(axiosError(404, { detail: "Team not found." }))).toBe("Team not found.");
  });
});
