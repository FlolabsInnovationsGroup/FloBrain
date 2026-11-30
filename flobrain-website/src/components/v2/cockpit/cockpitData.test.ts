import { describe, expect, it } from "vitest";
import {
  cockpitStateFrom,
  currentTasks,
  deadlineChip,
  greetingFor,
  hoursSummary,
  internshipWeek,
  mockCockpitData,
  weekRange,
} from "./cockpitData";

const now = new Date(2026, 10, 30, 15, 0); // Mon 30 Nov 2026, 3 PM local

describe("cockpit helpers", () => {
  it("reads the preview state", () => {
    expect(cockpitStateFrom("empty")).toBe("empty");
    expect(cockpitStateFrom("loading")).toBe("loading");
    expect(cockpitStateFrom(undefined)).toBe("default");
    expect(cockpitStateFrom("other")).toBe("default");
  });

  it("labels deadlines as overdue, today or a date", () => {
    expect(
      deadlineChip({ status: "todo", dueDate: new Date(2026, 10, 26, 17).toISOString() }, now)
    ).toEqual({
      kind: "overdue",
      label: "Overdue · 26 Nov",
    });
    expect(
      deadlineChip({ status: "todo", dueDate: new Date(2026, 10, 30, 9).toISOString() }, now)
    ).toEqual({
      kind: "today",
      label: "Due today",
    });
    expect(
      deadlineChip({ status: "todo", dueDate: new Date(2026, 11, 2, 9).toISOString() }, now)
    ).toEqual({
      kind: "upcoming",
      label: "Wed 2 Dec",
    });
  });

  it("keeps the five soonest open tasks", () => {
    const { shown, open } = currentTasks(mockCockpitData("default", now).tasks);
    expect(open).toBe(8);
    expect(shown).toHaveLength(5);
    expect(shown.every((task) => task.status !== "done")).toBe(true);
    const due = shown.map((task) => new Date(task.dueDate).getTime());
    expect([...due].sort((a, b) => a - b)).toEqual(due);
  });

  it("splits hours into categories", () => {
    const summary = hoursSummary({ onboarding: 24, masterclasses: 36, projects: 128 });
    expect(summary.total).toBe(188);
    expect(summary.parts.map((part) => part.percent)).toEqual([13, 19, 68]);
    expect(hoursSummary({ onboarding: 0, masterclasses: 0, projects: 0 }).parts[0].percent).toBe(0);
  });

  it("formats the week, the internship week and the greeting", () => {
    expect(weekRange(now)).toBe("Mon 30 Nov to Sun 6 Dec");
    expect(weekRange(new Date(2026, 10, 29, 12))).toBe("Mon 23 Nov to Sun 29 Nov");
    expect(internshipWeek("2026-09-07T09:00:00.000Z", now)).toBe(13);
    expect(greetingFor(new Date(2026, 10, 30, 9))).toBe("Good morning");
    expect(greetingFor(now)).toBe("Good afternoon");
    expect(greetingFor(new Date(2026, 10, 30, 20))).toBe("Good evening");
  });
});
