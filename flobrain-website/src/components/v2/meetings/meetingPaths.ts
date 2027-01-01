import { useSearchParams } from "next/navigation";

export const MEETINGS_HOME = "/meetings";

/** Backend meeting ids are positive integers. */
export function isMeetingId(value: string): boolean {
  return /^\d+$/.test(value);
}

/** An unescaped "+05:30" in a link arrives as " 05:30"; put the plus sign back. */
export function normalizeAt(value: string | null): string | null {
  return value ? value.replace(/ (\d{2}:?\d{2})$/, "+$1") : null;
}

/** Room, join or waiting page, keeping `at` (which session of a repeating meeting). */
export function meetingPath(
  meetingId: string,
  at: string | null,
  screen?: "join" | "waiting"
): string {
  const path = `${MEETINGS_HOME}/${encodeURIComponent(meetingId)}${screen ? `/${screen}` : ""}`;
  return at ? `${path}?at=${encodeURIComponent(at)}` : path;
}

export function useMeetingAt(): string | null {
  return normalizeAt(useSearchParams().get("at"));
}
