import type { VaultFile, VaultFileStatus, VaultFilters } from "@/types/vault";

export const STATUS_LABEL: Record<VaultFileStatus, string> = {
  wip: "WIP",
  pending: "Awaiting approval",
  approved: "Approved",
  outdated: "Outdated",
};

export const EMPTY_FILTERS: VaultFilters = {
  keyword: "",
  fileType: "",
  team: "",
  project: "",
  version: "",
  status: "",
};

const HOUR = 60 * 60 * 1000;

/** "Just now", "2h ago", "Yesterday", then "Dec 2". */
export function formatUpdated(iso: string, now: number = Date.now()): string {
  const date = new Date(iso);
  const diff = now - date.getTime();
  if (diff < HOUR) return "Just now";
  if (diff < 24 * HOUR) return `${Math.floor(diff / HOUR)}h ago`;
  if (diff < 48 * HOUR) return "Yesterday";
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

/** "Jun 10, 2026" */
export function formatLongDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

/** "3.4 MB", "820 KB", or null when the size is unknown (Figma links). */
export function formatSize(bytes: number | null): string | null {
  if (bytes == null) return null;
  if (bytes >= 1_000_000) return `${(bytes / 1_000_000).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1_000))} KB`;
}

/** "FloBrain · UX/UI · 3.4 MB" */
export function fileMeta(file: Pick<VaultFile, "project" | "team" | "sizeBytes">): string {
  return [file.project, file.team, formatSize(file.sizeBytes)].filter(Boolean).join(" · ");
}

/** Three-letter badge text, as on the file icons in the frames. */
export function badgeText(extension: string): string {
  return extension.slice(0, 3) || "FILE";
}
