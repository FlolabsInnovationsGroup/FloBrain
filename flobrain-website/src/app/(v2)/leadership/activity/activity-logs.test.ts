import { describe, expect, it } from "vitest";
import {
  EMPTY_ACTIVITY_FILTERS,
  calculateDurationMinutes,
  clampPage,
  filterActivityLogs,
  formatDuration,
  formatSummaryValue,
  formatTimeRange,
  getActivityFilterOptions,
  getPageCount,
  getPageRange,
  getPaginationItems,
  mapActivityLog,
  paginate,
  summarizeActivity,
} from "./activity-logs";
import { createMockActivityLogs } from "./mockData";

const NOW = new Date(2026, 4, 29, 17, 0);
const logs = createMockActivityLogs(NOW).map(mapActivityLog);

describe("durations", () => {
  it("calculates whole minutes from start and end, never negative", () => {
    const start = new Date(2026, 4, 29, 10, 24);
    expect(calculateDurationMinutes(start, new Date(2026, 4, 29, 10, 40))).toBe(16);
    expect(calculateDurationMinutes(start, new Date(2026, 4, 29, 10, 0))).toBe(0);
  });

  it("prefers the API duration and computes it when missing", () => {
    const base = createMockActivityLogs(NOW)[0];
    expect(mapActivityLog({ ...base, duration_minutes: 99 }).durationMinutes).toBe(99);
    expect(mapActivityLog({ ...base, duration_minutes: null }).durationMinutes).toBe(16);
    expect(mapActivityLog({ ...base, ended_at: null, duration_minutes: null }).durationMinutes).toBeNull();
  });

  it("formats durations", () => {
    expect(formatDuration(null)).toBe("—");
    expect(formatDuration(0)).toBe("< 1 Min");
    expect(formatDuration(1)).toBe("1 Min");
    expect(formatDuration(16)).toBe("16 Mins");
    expect(formatDuration(60)).toBe("1 Hr");
    expect(formatDuration(125)).toBe("2 Hrs 5 Mins");
  });
});

describe("time ranges", () => {
  it("shares the period when both ends match", () => {
    expect(formatTimeRange(new Date(2026, 4, 29, 10, 24), new Date(2026, 4, 29, 10, 40))).toBe(
      "10:24 – 10:40 AM",
    );
  });

  it("shows both periods across noon, and only the start with no end", () => {
    expect(formatTimeRange(new Date(2026, 4, 29, 11, 50), new Date(2026, 4, 29, 12, 10))).toBe(
      "11:50 AM – 12:10 PM",
    );
    expect(formatTimeRange(new Date(2026, 4, 29, 9, 5), null)).toBe("9:05 AM");
  });
});

describe("summary", () => {
  it("counts all activity, today's activity and today's distinct users", () => {
    const summary = summarizeActivity(logs, NOW);
    const today = logs.filter((log) => log.startedAt.getDate() === 29 && log.startedAt.getMonth() === 4);

    expect(summary.totalActivities).toBe(50);
    expect(summary.todaysActivities).toBe(8);
    expect(summary.usersActiveToday).toBe(new Set(today.map((log) => log.userId)).size);
    expect(formatSummaryValue(8)).toBe("08");
    expect(formatSummaryValue(250)).toBe("250");
  });
});

describe("filters", () => {
  it("returns everything with no filters", () => {
    expect(filterActivityLogs(logs, EMPTY_ACTIVITY_FILTERS)).toHaveLength(50);
  });

  it("filters independently and in combination", () => {
    const byType = filterActivityLogs(logs, { ...EMPTY_ACTIVITY_FILTERS, activityType: "Logged Time" });
    expect(byType.length).toBeGreaterThan(0);
    expect(byType.every((log) => log.activityType === "Logged Time")).toBe(true);

    const byTeam = filterActivityLogs(logs, { ...EMPTY_ACTIVITY_FILTERS, teamId: "team-design" });
    expect(byTeam.every((log) => log.teamId === "team-design")).toBe(true);

    const combined = filterActivityLogs(logs, {
      ...EMPTY_ACTIVITY_FILTERS,
      userId: "user-ceren",
      teamId: "team-design",
    });
    expect(combined.length).toBeGreaterThan(0);
    expect(combined.every((log) => log.userId === "user-ceren" && log.teamId === "team-design")).toBe(true);

    const impossible = filterActivityLogs(logs, {
      ...EMPTY_ACTIVITY_FILTERS,
      userId: "user-ceren",
      teamId: "team-backend",
    });
    expect(impossible).toHaveLength(0);
  });

  it("builds sorted, unique dropdown options from the data", () => {
    const options = getActivityFilterOptions(logs);
    const userLabels = options.users.map((option) => option.label);
    expect(userLabels).toEqual([...userLabels].sort((a, b) => a.localeCompare(b)));
    expect(new Set(userLabels).size).toBe(userLabels.length);
    expect(options.teams).toHaveLength(4);
    expect(options.projects).toHaveLength(4);
    expect(options.activityTypes.map((option) => option.value)).toContain("Created Project");
  });
});

describe("pagination", () => {
  it("pages, clamps and reports ranges", () => {
    expect(getPageCount(50, 7)).toBe(8);
    expect(getPageCount(0, 7)).toBe(1);
    expect(clampPage(12, 8)).toBe(8);
    expect(clampPage(0, 8)).toBe(1);
    expect(paginate(logs, 8, 7)).toHaveLength(1);
    expect(getPageRange(1, 7, 50)).toEqual({ from: 1, to: 7 });
    expect(getPageRange(8, 7, 50)).toEqual({ from: 50, to: 50 });
    expect(getPageRange(1, 7, 0)).toEqual({ from: 0, to: 0 });
  });

  it("collapses long page lists with ellipses", () => {
    expect(getPaginationItems(1, 8)).toEqual([1, 2, 3, 4, "ellipsis", 8]);
    expect(getPaginationItems(5, 8)).toEqual([1, "ellipsis", 4, 5, 6, "ellipsis", 8]);
    expect(getPaginationItems(6, 8)).toEqual([1, "ellipsis", 5, 6, 7, 8]);
    expect(getPaginationItems(4, 10)).toEqual([1, "ellipsis", 3, 4, 5, "ellipsis", 10]);
    expect(getPaginationItems(2, 5)).toEqual([1, 2, 3, 4, 5]);
  });
});
