import { describe, expect, it } from "vitest";

import { UPCOMING } from "@/test/meetings";
import { formatElapsed } from "./CallTimer";
import { toDeviceOptions } from "./mediaDevices";
import { meetingPath, normalizeAt } from "./meetingPaths";
import { formatDuration, toUpcomingList } from "./meetingViewModel";
import { nameInitials, safeName } from "./participantNames";

describe("meeting view model", () => {
  it("labels upcoming meetings and links to Flo-Meeting when there is no join URL", () => {
    const [meeting] = UPCOMING.results;
    const soon = new Date(Date.parse(meeting.starts_at) - 10 * 60_000);
    const list = toUpcomingList(
      { total_count: 1, results: [{ ...meeting, join_url: null }] },
      soon,
      "https://flobrain.test"
    );
    expect(list.upcomingMeetings[0]).toMatchObject({
      timeLabel: expect.stringMatching(/^Starting soon · /),
      tag: "Robotics",
      recurrence: "Weekly",
      linkUrl: "https://flobrain.test/meetings/7/join?at=2026-12-04T11%3A00%3A00%2B00%3A00",
    });
  });

  it("keeps the session in the address and repairs an unescaped plus sign", () => {
    expect(meetingPath("42", null)).toBe("/meetings/42");
    expect(normalizeAt("2026-12-04T11:00:00 05:30")).toBe("2026-12-04T11:00:00+05:30");
  });

  it("formats durations, elapsed time and initials", () => {
    expect(formatDuration(2893)).toBe("48:13");
    expect(formatDuration(3738)).toBe("1:02:18");
    expect(formatElapsed(3_725_000)).toBe("01:02:05");
    expect(formatElapsed(-5)).toBe("00:00:00");
    expect(nameInitials("Kendra Jane Avery")).toBe("KA");
    expect(nameInitials("")).toBe("");
    expect(safeName(" someone@example.com ")).toBe("");
  });

  it("numbers devices whose names the browser hides", () => {
    const devices = [{ kind: "videoinput", deviceId: "a", label: "" }] as MediaDeviceInfo[];
    expect(toDeviceOptions(devices)).toContainEqual({ id: "a", kind: "camera", label: "Camera 1" });
  });
});
