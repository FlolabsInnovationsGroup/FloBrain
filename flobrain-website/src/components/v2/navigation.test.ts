import { describe, expect, it } from "vitest";
import {
  workspaceTabLabel,
  isLeadershipNavActive,
  isSidebarNavActive,
  isV2ShellRoute,
  showLeadershipSearch,
} from "./navigation";

describe("V2 navigation active state", () => {
  it("marks the matching primary item and keeps Leadership active on nested routes", () => {
    expect(isSidebarNavActive("/leadership/dashboard", "/leadership/teams")).toBe(true);
    expect(isSidebarNavActive("/leadership/dashboard", "/leadership/dashboard")).toBe(true);
    expect(isSidebarNavActive("/leaderboard", "/leaderboard")).toBe(true);
    expect(isSidebarNavActive("/leaderboard", "/leadership/teams")).toBe(false);
    expect(isSidebarNavActive("/leadership/dashboard", "/leaderboard")).toBe(false);
    expect(isSidebarNavActive("/tasks", "/leadership/teams")).toBe(false);
    expect(isSidebarNavActive("/docs", "/docs")).toBe(true);
    expect(isSidebarNavActive("/tasks", "/tasks/later")).toBe(true);
  });

  it("selects Dashboard only on /leadership/dashboard", () => {
    expect(isLeadershipNavActive("/leadership/dashboard", "/leadership/dashboard")).toBe(true);
    expect(isLeadershipNavActive("/leadership/dashboard", "/leadership/teams")).toBe(false);
    expect(isLeadershipNavActive("/leadership/teams", "/leadership/teams")).toBe(true);
    expect(isLeadershipNavActive("/leadership/activity", "/leadership/activity")).toBe(true);
  });

  it("shows search only on the leadership dashboard", () => {
    expect(showLeadershipSearch("/leadership/dashboard")).toBe(true);
    expect(showLeadershipSearch("/leadership/teams")).toBe(false);
    expect(showLeadershipSearch("/leadership/interns")).toBe(false);
    expect(showLeadershipSearch("/leadership/projects")).toBe(false);
    expect(showLeadershipSearch("/leadership/tasks")).toBe(false);
    expect(showLeadershipSearch("/docs")).toBe(false);
  });

  it("treats Lead Controls routes as V2 shell pages", () => {
    expect(isV2ShellRoute("/leadership")).toBe(true);
    expect(isV2ShellRoute("/leaderboard")).toBe(true);
    expect(isV2ShellRoute("/leadership/dashboard")).toBe(true);
    expect(isV2ShellRoute("/leadership/teams")).toBe(true);
    expect(isV2ShellRoute("/leadership/teams/new")).toBe(true);
    expect(isV2ShellRoute("/leadership/projects/new")).toBe(true);
    expect(isV2ShellRoute("/leadership/tasks/new")).toBe(true);
    expect(isV2ShellRoute("/tasks")).toBe(true);
    expect(isV2ShellRoute("/meetings")).toBe(true);
    expect(isV2ShellRoute("/masterclass")).toBe(true);
    expect(isV2ShellRoute("/my-profile")).toBe(true);
    expect(isV2ShellRoute("/my-profile/edit")).toBe(true);
    expect(isV2ShellRoute("/my-profile/status-rules")).toBe(true);
    expect(isV2ShellRoute("/team-directory/alex-morgan")).toBe(true);

    expect(isV2ShellRoute("/")).toBe(false);
    expect(isV2ShellRoute("/dashboard")).toBe(false);
  });

  it("titles the workspace tab after the current section", () => {
    expect(workspaceTabLabel("/leadership/activity")).toBe("Leadership");
    expect(workspaceTabLabel("/tasks")).toBe("My Tasks");
    expect(workspaceTabLabel("/tasks/my-task-1")).toBe("My Tasks");
    expect(workspaceTabLabel("/docs")).toBe("Flo-Docs");
    expect(workspaceTabLabel("/intern-dashboard")).toBe("Intern Dashboard");
    expect(workspaceTabLabel("/ai-buddies")).toBe("Intern Chat.ai");
    expect(workspaceTabLabel("/ai-buddies/rooms/abc")).toBe("Intern Chat.ai");
    expect(workspaceTabLabel("/my-profile")).toBe("My Profile");
    expect(workspaceTabLabel("/my-profile/edit")).toBe("My Profile");
    expect(workspaceTabLabel("/my-profile/status-rules")).toBe("Status rules");
    expect(workspaceTabLabel("/team-directory/alex-morgan")).toBe("Team Directory");
  });
});
