import type { MeetingDetailApi } from "@/lib/api/meetings";

export const UNKNOWN_PARTICIPANT = "FloBrain user";

/** A usable display name, or "" when it is missing or looks like an email address. */
export function safeName(name: string | null | undefined): string {
  const trimmed = name?.trim() ?? "";
  return /\S+@\S+/.test(trimmed) ? "" : trimmed;
}

/** User id → name for the host and everyone invited. */
export function meetingNames(
  meeting: Pick<MeetingDetailApi, "host" | "invited">
): ReadonlyMap<string, string> {
  return new Map(
    [...meeting.invited, meeting.host].map((person) => [person.id, safeName(person.name)])
  );
}

/** The invitee list wins; LiveKit's own name covers team members who weren't invited. */
export function participantName(
  names: ReadonlyMap<string, string>,
  participant: { identity: string; name?: string }
): string {
  return names.get(participant.identity) || safeName(participant.name) || UNKNOWN_PARTICIPANT;
}

/** "Kendra Avery" → "KA" */
export function nameInitials(name: string): string {
  const words = name.split(/\s+/).filter(Boolean);
  const letters = words.length > 1 ? [words[0], words[words.length - 1]] : words;
  return letters.map((word) => Array.from(word)[0].toUpperCase()).join("");
}
