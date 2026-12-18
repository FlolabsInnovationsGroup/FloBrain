/**
 * Weekly intern scorecards (team leads).
 *
 * GET  /api/scorecards/?week=&team_id=                 interns to score (403 if no team led)
 * GET  /api/scorecards/{intern_id}/?week=&team_id=      one scorecard
 * PUT  /api/scorecards/{intern_id}/?week=&team_id=      save a draft (maps are replaced whole)
 * POST /api/scorecards/{intern_id}/submit/?week=&team_id=   submit; read-only afterwards
 * GET  /api/scorecards/{intern_id}/pdf/?week=&team_id=  PDF export
 *
 * `week` is any YYYY-MM-DD inside the week; omitted = current week.
 */

import { apiClient } from "../axios";
import { downloadFile } from "./common";

/** scorecards.models.BLOCKS */
export const SCORECARD_BLOCKS = [
  "quality",
  "team-goals",
  "initiative",
  "learning",
  "collaboration",
  "communication",
  "mentorship",
] as const;
export type ScorecardBlock = (typeof SCORECARD_BLOCKS)[number];

/** scorecards.models.SECTIONS */
export const SCORECARD_SECTIONS = {
  work: ["quality", "team-goals"],
  growth: ["initiative", "learning"],
  people: ["collaboration", "communication", "mentorship"],
} as const satisfies Record<string, readonly ScorecardBlock[]>;
export type ScorecardSection = keyof typeof SCORECARD_SECTIONS;

/** scorecards.models.RATING_VALUES */
export const RATING_VALUES = ["1", "2", "3", "4", "no"] as const;
export type RatingValue = (typeof RATING_VALUES)[number];

export type MetricDecision = "confirm" | "flag";
export type ScorecardStatus = "Not started" | "Draft" | "Submitted";

/** Backend limits (scorecards/views.py). */
export const COMMENT_MAX = 1000;
export const TEXT_MAX = 2000;

export type ScorecardWeekApi = { start: string; end: string; label: string };

export type ScorecardListInternApi = {
  id: string;
  name: string;
  department: string;
  team_id: number;
  status: ScorecardStatus;
  hours: number;
  rank: number | null;
};

export type ScorecardListApi = {
  week: ScorecardWeekApi;
  stats: { interns_to_score: number; submitted: number; drafts: number; flags_raised: number };
  interns: ScorecardListInternApi[];
};

export type TrackedMetricApi = {
  id: string;
  metric: string;
  source: string;
  /** null when the source isn't connected (no decision needed). */
  value: string | null;
  decision: MetricDecision | null;
  note?: string;
};

export type ScorecardDetailApi = {
  intern: { id: string; name: string; department: string };
  team_id: number | null;
  week: ScorecardWeekApi;
  status: ScorecardStatus;
  hours: number;
  rank: number | null;
  tracked: TrackedMetricApi[];
  ratings: Partial<Record<ScorecardBlock, RatingValue>>;
  comments: Partial<Record<ScorecardBlock, string>>;
  strengths: string;
  focus: string;
  summary: {
    overall: number | null;
    sections: Record<ScorecardSection, number | null>;
    level: string | null;
    delta_vs_last: number | null;
    trend: { week_start: string; overall: number | null }[];
  };
  submitted_at: string | null;
  updated_at: string | null;
};

export type ScorecardPayload = {
  ratings: Partial<Record<ScorecardBlock, RatingValue>>;
  comments: Partial<Record<ScorecardBlock, string>>;
  decisions: Partial<Record<string, MetricDecision>>;
  strengths: string;
  focus: string;
};

export type ScorecardRef = { internId: string; teamId?: number | null; week?: string };

/** 400 body of POST .../submit/ when something is missing. */
export type ScorecardMissingApi = {
  ratings?: string[];
  comments?: string[];
  decisions?: string[];
  focus?: boolean;
};

export const scorecardKeys = {
  all: ["scorecards"] as const,
  list: (week?: string) => ["scorecards", "list", week ?? "current"] as const,
  detail: ({ internId, teamId, week }: ScorecardRef) =>
    ["scorecards", "detail", internId, teamId ?? null, week ?? "current"] as const,
};

function refParams(ref: Omit<ScorecardRef, "internId">): Record<string, string> {
  const params: Record<string, string> = {};
  if (ref.week) params.week = ref.week;
  if (ref.teamId !== undefined && ref.teamId !== null) params.team_id = String(ref.teamId);
  return params;
}

function internPath(internId: string): string {
  return `/api/scorecards/${encodeURIComponent(internId)}/`;
}

export async function fetchScorecards(week?: string): Promise<ScorecardListApi> {
  const { data } = await apiClient.get<ScorecardListApi>("/api/scorecards/", {
    params: refParams({ week }),
  });
  return data;
}

export async function fetchScorecard(ref: ScorecardRef): Promise<ScorecardDetailApi> {
  const { data } = await apiClient.get<ScorecardDetailApi>(internPath(ref.internId), {
    params: refParams(ref),
  });
  return data;
}

export async function saveScorecardDraft(
  ref: ScorecardRef,
  payload: ScorecardPayload
): Promise<ScorecardDetailApi> {
  const { data } = await apiClient.put<ScorecardDetailApi>(internPath(ref.internId), payload, {
    params: refParams(ref),
  });
  return data;
}

export async function submitScorecard(
  ref: ScorecardRef,
  payload: ScorecardPayload
): Promise<ScorecardDetailApi> {
  const { data } = await apiClient.post<ScorecardDetailApi>(
    `${internPath(ref.internId)}submit/`,
    payload,
    { params: refParams(ref) }
  );
  return data;
}

export function downloadScorecardPdf(ref: ScorecardRef, fallbackName = "scorecard.pdf"): Promise<void> {
  return downloadFile(`${internPath(ref.internId)}pdf/`, fallbackName, refParams(ref));
}

/** Average of the 1–4 ratings ("no" = not observed is skipped), like the backend's _score. */
export function averageRating(values: (RatingValue | undefined)[]): number | null {
  const numbers = values.filter((v): v is "1" | "2" | "3" | "4" => !!v && v !== "no").map(Number);
  if (numbers.length === 0) return null;
  return Math.round((numbers.reduce((a, b) => a + b, 0) / numbers.length) * 100) / 100;
}

/** Backend level_for(). */
export function levelFor(overall: number | null): string | null {
  if (overall === null) return null;
  if (overall >= 3.5) return "Exceeding";
  if (overall >= 2.5) return "Meeting";
  if (overall >= 1.5) return "Developing";
  return "Needs support";
}

/** Mirrors the backend's submit_problems() so the form can warn before posting. */
export function scorecardMissing(payload: ScorecardPayload, tracked: TrackedMetricApi[]): ScorecardMissingApi {
  const missing: ScorecardMissingApi = {};
  const unrated = SCORECARD_BLOCKS.filter((b) => !payload.ratings[b]);
  if (unrated.length) missing.ratings = unrated;
  const needComment = SCORECARD_BLOCKS.filter(
    (b) => (payload.ratings[b] === "1" || payload.ratings[b] === "4") && !payload.comments[b]?.trim()
  );
  if (needComment.length) missing.comments = needComment;
  const undecided = tracked.filter((row) => row.value !== null && !payload.decisions[row.id]).map((r) => r.id);
  if (undecided.length) missing.decisions = undecided;
  if (!payload.focus.trim()) missing.focus = true;
  return missing;
}
