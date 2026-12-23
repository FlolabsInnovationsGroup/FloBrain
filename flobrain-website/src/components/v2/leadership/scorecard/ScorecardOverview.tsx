"use client";

import Link from "next/link";
import { Check, ChevronLeft, ChevronRight, Download, Flag, Plus } from "lucide-react";
import { useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import DataTable from "@/components/v2/DataTable";
import { ErrorBlock, LEAD_ONLY, LoadingBlock } from "@/components/v2/leadership/dashboard/QueryStates";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import {
  COMMENT_MAX,
  SCORECARD_SECTIONS,
  TEXT_MAX,
  averageRating,
  downloadScorecardPdf,
  fetchScorecard,
  fetchScorecards,
  levelFor,
  saveScorecardDraft,
  scorecardKeys,
  scorecardMissing,
  submitScorecard,
  type MetricDecision,
  type RatingValue,
  type ScorecardBlock,
  type ScorecardDetailApi,
  type ScorecardListInternApi,
  type ScorecardMissingApi,
  type ScorecardPayload,
  type ScorecardRef,
  type ScorecardSection,
  type ScorecardStatus,
} from "@/lib/api/scorecards";
import { cn } from "@/lib/utils";
import { RATING_SECTIONS } from "./ratingSections";

const MAX_WEEKS_BACK = 52;

const BUTTON_CLASS =
  "inline-flex h-9 cursor-pointer items-center justify-center gap-1.5 whitespace-nowrap rounded-[5px] border border-[var(--fb-v2-border)] bg-transparent px-3.5 text-[0.8125rem] font-medium leading-none text-[var(--fb-v2-text)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)] disabled:cursor-not-allowed disabled:opacity-50";

const PRIMARY_BUTTON_CLASS = cn(
  BUTTON_CLASS,
  "border-[var(--fb-v2-accent)] bg-[var(--fb-v2-accent)] text-[var(--fb-v2-on-accent)] hover:border-[var(--fb-v2-accent-hover)] hover:bg-[var(--fb-v2-accent-hover)]"
);

const INPUT_CLASS =
  "h-9 w-full rounded-[5px] border border-[var(--fb-v2-input-border)] bg-[var(--fb-v2-input-bg)] px-3 font-[inherit] text-[0.8125rem] leading-none text-[var(--fb-v2-text)] placeholder:text-[var(--fb-v2-text-subtle)] focus:border-[var(--fb-v2-focus-ring)] focus:outline-none focus:ring-[3px] focus:ring-[var(--fb-v2-accent-subtle)] disabled:cursor-not-allowed disabled:opacity-70 aria-[invalid=true]:border-[var(--fb-v2-warning)]";

const FIELD_LABEL_CLASS = "text-xs font-semibold leading-[1.3] text-[var(--fb-v2-text-muted)]";

const SECTION_TITLES: Record<ScorecardSection, string> = { work: "Work", growth: "Growth", people: "People" };

const BLOCK_TITLES = Object.fromEntries(
  RATING_SECTIONS.flatMap((section) => section.blocks.map((block) => [block.id, block.title]))
) as Record<ScorecardBlock, string>;

const STATUS_TEXT: Record<ScorecardStatus, string> = {
  Submitted: "text-[var(--fb-v2-success)]",
  Draft: "text-[var(--fb-v2-warning)]",
  "Not started": "text-[var(--fb-v2-text-subtle)]",
};

function getInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length >= 2) return `${words[0][0]}${words[1][0]}`.toUpperCase();
  return words[0]?.slice(0, 2).toUpperCase() || "?";
}

/** YYYY-MM-DD ± days, calendar math in UTC so time zones can't shift the day. */
function addDays(isoDate: string, days: number): string {
  const date = new Date(`${isoDate}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function formatScore(value: number | null | undefined): string {
  return value === null || value === undefined ? "–" : value.toFixed(2).replace(/\.?0+$/, "");
}

function formatWeekStart(isoDate: string): string {
  return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

function missingMessages(missing: ScorecardMissingApi, detail: ScorecardDetailApi): string[] {
  const messages: string[] = [];
  if (missing.ratings?.length) {
    messages.push(`Rate: ${missing.ratings.map((b) => BLOCK_TITLES[b as ScorecardBlock] ?? b).join(", ")}`);
  }
  if (missing.comments?.length) {
    messages.push(
      `Add a comment for each 1 or 4: ${missing.comments.map((b) => BLOCK_TITLES[b as ScorecardBlock] ?? b).join(", ")}`
    );
  }
  if (missing.decisions?.length) {
    const names = missing.decisions.map((id) => detail.tracked.find((row) => row.id === id)?.metric ?? id);
    messages.push(`Confirm or flag: ${names.join(", ")}`);
  }
  if (missing.focus) messages.push("Add a focus for next week");
  return messages;
}

/** Pulls the backend's `missing` block out of a 400 from POST .../submit/. */
function serverMissing(error: unknown): ScorecardMissingApi | null {
  if (apiErrorStatus(error) !== 400) return null;
  const data = (error as { response?: { data?: unknown } }).response?.data;
  if (data && typeof data === "object" && "missing" in data) {
    const missing = (data as { missing: unknown }).missing;
    if (missing && typeof missing === "object") return missing as ScorecardMissingApi;
  }
  return null;
}

// ─── Editor ──────────────────────────────────────────────────────────────────

type ScorecardEditorProps = {
  detail: ScorecardDetailApi;
  cardRef: ScorecardRef;
};

/**
 * Tracked numbers, ratings and the summary for one intern + week.
 * Keyed by intern/week in the parent, so its draft state starts from the server copy.
 */
function ScorecardEditor({ detail, cardRef }: ScorecardEditorProps) {
  const queryClient = useQueryClient();
  const [ratings, setRatings] = useState<ScorecardPayload["ratings"]>(() => ({ ...detail.ratings }));
  const [comments, setComments] = useState<ScorecardPayload["comments"]>(() => ({ ...detail.comments }));
  const [decisions, setDecisions] = useState<ScorecardPayload["decisions"]>(() =>
    Object.fromEntries(
      detail.tracked.filter((row) => row.decision).map((row) => [row.id, row.decision as MetricDecision])
    )
  );
  const [strengths, setStrengths] = useState(detail.strengths);
  const [focus, setFocus] = useState(detail.focus);
  const [confirming, setConfirming] = useState(false);
  const [problems, setProblems] = useState<string[]>([]);
  const [notice, setNotice] = useState("");
  const [showHelp, setShowHelp] = useState(false);

  const readOnly = detail.status === "Submitted";
  const payload: ScorecardPayload = { ratings, comments, decisions, strengths, focus };

  function onSaved(next: ScorecardDetailApi) {
    queryClient.setQueryData(scorecardKeys.detail(cardRef), next);
    void queryClient.invalidateQueries({ queryKey: scorecardKeys.list(cardRef.week) });
  }

  const save = useMutation({
    mutationFn: (body: ScorecardPayload) => saveScorecardDraft(cardRef, body),
    onSuccess: (next) => {
      onSaved(next);
      setNotice("Draft saved.");
    },
  });

  const submit = useMutation({
    mutationFn: (body: ScorecardPayload) => submitScorecard(cardRef, body),
    onSuccess: (next) => {
      onSaved(next);
      setNotice("Scorecard submitted.");
    },
    onError: (error) => {
      const missing = serverMissing(error);
      if (missing) setProblems(missingMessages(missing, detail));
      // 409: submitted or changed elsewhere — reload the server copy.
      if (apiErrorStatus(error) === 409) {
        void queryClient.invalidateQueries({ queryKey: scorecardKeys.detail(cardRef) });
      }
    },
  });

  const busy = save.isPending || submit.isPending;
  const disabled = readOnly || busy;
  const mutationError = save.error ?? submit.error;

  function edit<T>(setter: (fn: (prev: T) => T) => void, fn: (prev: T) => T) {
    setNotice("");
    setProblems([]);
    setConfirming(false);
    setter(fn);
  }

  function toggleDecision(id: string, decision: MetricDecision) {
    edit(setDecisions, (prev) => {
      const next = { ...prev };
      if (next[id] === decision) delete next[id];
      else next[id] = decision;
      return next;
    });
  }

  function requestSubmit() {
    save.reset();
    submit.reset();
    const messages = missingMessages(scorecardMissing(payload, detail.tracked), detail);
    setProblems(messages);
    setConfirming(messages.length === 0);
  }

  // Live scores while editing; the stored score once submitted.
  const liveSections = Object.fromEntries(
    (Object.keys(SCORECARD_SECTIONS) as ScorecardSection[]).map((name) => [
      name,
      averageRating(SCORECARD_SECTIONS[name].map((block) => ratings[block])),
    ])
  ) as Record<ScorecardSection, number | null>;
  const sections = readOnly ? detail.summary.sections : liveSections;
  const overall = readOnly
    ? detail.summary.overall
    : averageRating(RATING_SECTIONS.flatMap((s) => s.blocks.map((b) => ratings[b.id])));
  const level = readOnly ? detail.summary.level : levelFor(overall);
  const previousTrend = detail.summary.trend.slice(0, -1);
  const lastWeek = previousTrend.at(-1)?.overall ?? null;
  const delta = overall !== null && lastWeek !== null ? Math.round((overall - lastWeek) * 100) / 100 : null;
  const trend = [...previousTrend, { week_start: detail.week.start, overall }];

  return (
    <div className="flex min-w-0 flex-col gap-4">
      {readOnly && (
        <p
          role="status"
          className="m-0 rounded-md border border-[var(--fb-v2-success)] bg-[var(--fb-v2-success-subtle)] px-4 py-2.5 text-[0.8125rem] text-[var(--fb-v2-success)]"
        >
          Submitted
          {detail.submitted_at ? ` on ${new Date(detail.submitted_at).toLocaleDateString("en-US")}` : ""}.
          This scorecard is read-only.
        </p>
      )}

      <DataTable title="Tracked this week" headings={["Metric", "Source", "Value", "Confirm/Flag"]}>
        {detail.tracked.map((row) => {
          const decision = decisions[row.id];
          const notConnected = row.value === null;

          return (
            <tr key={row.id}>
              <td>{row.metric}</td>
              <td>{row.source}</td>
              <td>{notConnected ? (row.note ?? "not connected") : row.value}</td>
              <td>
                {notConnected ? (
                  <span className="text-xs text-[var(--fb-v2-text-subtle)]">Nothing to confirm</span>
                ) : (
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      disabled={disabled}
                      className={cn(
                        "inline-flex h-7 cursor-pointer items-center gap-1 whitespace-nowrap rounded-[4px] border border-[var(--fb-v2-border)] bg-transparent px-2.5 text-xs font-bold leading-none text-[var(--fb-v2-text-muted)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] hover:text-[var(--fb-v2-text)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)] disabled:cursor-not-allowed",
                        decision === "confirm" &&
                          "border-[var(--fb-v2-success)] bg-[var(--fb-v2-success)] text-[var(--fb-v2-on-accent)] hover:bg-[var(--fb-v2-success)] hover:text-[var(--fb-v2-on-accent)]"
                      )}
                      aria-pressed={decision === "confirm"}
                      onClick={() => toggleDecision(row.id, "confirm")}
                    >
                      <Check size={12} strokeWidth={2.5} aria-hidden="true" />
                      Confirm
                    </button>
                    <button
                      type="button"
                      disabled={disabled}
                      className={cn(
                        "inline-flex h-7 cursor-pointer items-center gap-1 whitespace-nowrap rounded-[4px] border border-[var(--fb-v2-border)] bg-transparent px-2.5 text-xs font-bold leading-none text-[var(--fb-v2-text-muted)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] hover:text-[var(--fb-v2-text)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)] disabled:cursor-not-allowed",
                        decision === "flag" &&
                          "border-[var(--fb-v2-error)] bg-[var(--fb-v2-error-subtle)] text-[var(--fb-v2-error)] hover:bg-[var(--fb-v2-error-subtle)] hover:text-[var(--fb-v2-error)]"
                      )}
                      aria-pressed={decision === "flag"}
                      onClick={() => toggleDecision(row.id, "flag")}
                    >
                      <Flag size={12} strokeWidth={2.5} aria-hidden="true" />
                      Flag
                    </button>
                  </div>
                )}
              </td>
            </tr>
          );
        })}
      </DataTable>

      {RATING_SECTIONS.map((section) => (
        <section
          key={section.id}
          className="flex min-w-0 flex-col gap-3"
          aria-labelledby={`scorecard-${section.id}-title`}
        >
          <header className="flex items-center justify-between gap-3">
            <h2
              id={`scorecard-${section.id}-title`}
              className="m-0 text-base font-semibold leading-[1.3] text-[var(--fb-v2-heading)]"
            >
              {section.title}
            </h2>
            <span className="text-xs font-medium leading-[1.3] text-[var(--fb-v2-text-muted)]">
              avg {formatScore(sections[section.id])}
            </span>
          </header>

          {section.blocks.map((block) => {
            const needsComment =
              (ratings[block.id] === "1" || ratings[block.id] === "4") && !comments[block.id]?.trim();

            return (
              <div
                key={block.id}
                className="flex flex-col gap-2.5 rounded-md border border-[var(--fb-v2-border)] bg-[var(--fb-v2-metric-bg)] p-4"
              >
                <h3 className="m-0 text-sm font-semibold leading-[1.3] text-[var(--fb-v2-heading)]">
                  {block.title}
                </h3>
                <p className="-mt-1.5 mb-0.5 text-[0.8125rem] leading-[1.4] text-[var(--fb-v2-text-muted)]">
                  {block.question}
                </p>
                <fieldset
                  className="m-0 flex min-w-0 flex-col gap-3 border-0 p-0"
                  aria-label={block.question}
                  disabled={disabled}
                >
                  <div className="grid grid-cols-5 gap-2 @max-[44rem]/scorecard:grid-cols-[repeat(auto-fit,minmax(8rem,1fr))]">
                    {block.options.map((option) => {
                      const isSelected = ratings[block.id] === option.value;

                      return (
                        <label
                          key={option.value}
                          className={cn(
                            "flex min-h-[6.25rem] cursor-pointer flex-col items-start justify-start gap-1.5 rounded-[5px] border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface)] p-2.5 text-left text-[var(--fb-v2-text)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[var(--fb-v2-focus-ring)] has-[:disabled]:cursor-not-allowed",
                            isSelected &&
                              "border-[var(--fb-v2-accent)] bg-[var(--fb-v2-accent)] text-[var(--fb-v2-on-accent)] hover:bg-[var(--fb-v2-accent)]"
                          )}
                        >
                          <input
                            type="radio"
                            name={`rating-${block.id}`}
                            value={option.value}
                            checked={isSelected}
                            onChange={() =>
                              edit(setRatings, (prev) => ({ ...prev, [block.id]: option.value as RatingValue }))
                            }
                            className="sr-only"
                          />
                          <span className="flex flex-wrap items-baseline gap-1.5">
                            <span className="text-[1.0625rem] font-bold leading-none">
                              {option.value === "no" ? "N/O" : option.value}
                            </span>
                            {option.label ? (
                              <span className="text-[0.8125rem] font-semibold leading-[1.2]">{option.label}</span>
                            ) : null}
                          </span>
                          {option.description ? (
                            <span
                              className={cn(
                                "text-[0.6875rem] font-normal leading-[1.4]",
                                isSelected
                                  ? "text-[var(--fb-v2-on-accent)] opacity-85"
                                  : "text-[var(--fb-v2-text-muted)]"
                              )}
                            >
                              {option.description}
                            </span>
                          ) : null}
                        </label>
                      );
                    })}
                  </div>
                </fieldset>

                <label className="flex flex-col gap-1.5">
                  <span className={FIELD_LABEL_CLASS}>Example or comment (required for a 1 or a 4)</span>
                  <input
                    type="text"
                    className={INPUT_CLASS}
                    value={comments[block.id] ?? ""}
                    maxLength={COMMENT_MAX}
                    disabled={disabled}
                    aria-invalid={needsComment || undefined}
                    onChange={(event) => {
                      const value = event.target.value;
                      edit(setComments, (prev) => ({ ...prev, [block.id]: value }));
                    }}
                    placeholder="Add a comment…"
                  />
                </label>
              </div>
            );
          })}
        </section>
      ))}

      <section className="flex min-w-0 flex-col gap-3" aria-labelledby="scorecard-summary-title">
        <h2
          id="scorecard-summary-title"
          className="m-0 text-base font-semibold leading-[1.3] text-[var(--fb-v2-heading)]"
        >
          Summary
        </h2>
        <div className="flex flex-col gap-3.5 rounded-md border border-[var(--fb-v2-border)] bg-[var(--fb-v2-metric-bg)] p-4">
          <div className="grid min-w-0 grid-cols-[auto_auto_minmax(0,1fr)] items-center gap-8 @max-[44rem]/scorecard:grid-cols-1 @max-[44rem]/scorecard:items-start">
            <div className="min-w-[6rem]">
              <p className="mb-0 mt-0.5 text-[0.6875rem] font-semibold uppercase leading-[1.3] tracking-[0.04em] text-[var(--fb-v2-text-muted)]">
                Overall this week
              </p>
              <p className="mb-0 mt-0.5 flex items-baseline gap-0.5 text-[2.75rem] font-bold leading-none text-[var(--fb-v2-heading)]">
                {formatScore(overall)}/4
              </p>
              <p className="mb-0 mt-1.5 text-xs leading-[1.3] text-[var(--fb-v2-success)]">
                {level ?? "Not rated yet"}
                {delta !== null ? ` • ${delta > 0 ? "+" : ""}${formatScore(delta)} vs last` : ""}
              </p>
            </div>

            <div
              className="flex min-h-[3.25rem] min-w-[7rem] flex-col items-center justify-center gap-1 rounded-md border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface)] px-3.5 py-2.5 text-center text-xs leading-[1.3] text-[var(--fb-v2-text-muted)]"
              aria-label="Trend: last 3 + this week"
            >
              <span>Trend: last 3 + this week</span>
              <span className="flex gap-2 tabular-nums text-[var(--fb-v2-text)]">
                {trend.map((point) => (
                  <span key={point.week_start} title={`Week of ${formatWeekStart(point.week_start)}`}>
                    {formatScore(point.overall)}
                  </span>
                ))}
              </span>
            </div>

            <ul className="m-0 flex min-w-0 list-none flex-col gap-3 p-0">
              {(Object.keys(SECTION_TITLES) as ScorecardSection[]).map((name) => {
                const value = sections[name];
                return (
                  <li key={name} className="grid grid-cols-[3.5rem_minmax(0,1fr)_2.25rem] items-center gap-2.5">
                    <span className="text-[0.8125rem] leading-[1.3] text-[var(--fb-v2-text)]">
                      {SECTION_TITLES[name]}
                    </span>
                    <span
                      className="block h-2 overflow-hidden rounded-full bg-[var(--fb-v2-accent-subtle)]"
                      aria-hidden="true"
                    >
                      <span
                        className="block h-full rounded-[inherit] bg-[var(--fb-v2-accent)]"
                        style={{ width: `${value === null ? 0 : (value / 4) * 100}%` }}
                      />
                    </span>
                    <span className="text-right text-xs font-semibold leading-[1.3] text-[var(--fb-v2-text-muted)]">
                      {formatScore(value)}/4
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>

          <div className="grid grid-cols-2 gap-3 @max-[44rem]/scorecard:grid-cols-1">
            <label className="flex min-w-0 flex-col gap-1.5">
              <span className={FIELD_LABEL_CLASS}>Strengths this week</span>
              <input
                type="text"
                className={INPUT_CLASS}
                value={strengths}
                maxLength={TEXT_MAX}
                disabled={disabled}
                onChange={(event) => {
                  const value = event.target.value;
                  edit(setStrengths, () => value);
                }}
                placeholder="What should they keep doing?"
              />
            </label>
            <label className="flex min-w-0 flex-col gap-1.5">
              <span className={FIELD_LABEL_CLASS}>Focus for next week (required)</span>
              <input
                type="text"
                className={INPUT_CLASS}
                value={focus}
                maxLength={TEXT_MAX}
                disabled={disabled}
                onChange={(event) => {
                  const value = event.target.value;
                  edit(setFocus, () => value);
                }}
                placeholder="One or two specific things to work on"
              />
            </label>
          </div>

          {problems.length > 0 && (
            <div role="alert" className="text-xs leading-[1.4] text-[var(--fb-v2-warning)]">
              <p className="m-0 font-semibold">Before you submit:</p>
              <ul className="m-0 list-disc pl-5">
                {problems.map((problem) => (
                  <li key={problem}>{problem}</li>
                ))}
              </ul>
            </div>
          )}

          {mutationError && !serverMissing(mutationError) && (
            <p role="alert" className="m-0 text-xs text-[var(--fb-v2-error)]">
              {apiErrorMessage(mutationError)}
            </p>
          )}

          {notice && !mutationError && (
            <p role="status" className="m-0 text-xs text-[var(--fb-v2-success)]">
              {notice}
            </p>
          )}

          {!readOnly && (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="m-0 text-xs leading-[1.4] text-[var(--fb-v2-warning)]">
                Before you submit: rate every metric, confirm or flag every number, add a focus
              </p>

              {confirming ? (
                <div
                  role="group"
                  aria-label="Confirm submit"
                  className="flex flex-wrap items-center gap-2 text-xs text-[var(--fb-v2-text)]"
                >
                  <span>Submit now? You can&apos;t change it afterwards.</span>
                  <button
                    type="button"
                    className={BUTTON_CLASS}
                    disabled={busy}
                    onClick={() => setConfirming(false)}
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    className={PRIMARY_BUTTON_CLASS}
                    disabled={busy}
                    onClick={() => {
                      setConfirming(false);
                      submit.mutate(payload);
                    }}
                  >
                    {submit.isPending ? "Submitting…" : "Yes, submit"}
                  </button>
                </div>
              ) : (
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    className={BUTTON_CLASS}
                    disabled={busy}
                    onClick={() => {
                      submit.reset();
                      setProblems([]);
                      save.mutate(payload);
                    }}
                  >
                    {save.isPending ? "Saving…" : "Save Draft"}
                  </button>
                  <button type="button" className={PRIMARY_BUTTON_CLASS} disabled={busy} onClick={requestSubmit}>
                    {submit.isPending ? "Submitting…" : "Submit Scorecard"}
                  </button>
                </div>
              )}
            </div>
          )}

          <button
            type="button"
            aria-expanded={showHelp}
            onClick={() => setShowHelp((open) => !open)}
            className="cursor-pointer self-start rounded-sm border-0 bg-transparent p-0 text-xs leading-[1.3] text-[var(--fb-v2-text-muted)] underline hover:text-[var(--fb-v2-text)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]"
          >
            How scoring works
          </button>
          {showHelp && (
            <p className="m-0 text-xs leading-[1.5] text-[var(--fb-v2-text-muted)]">
              Each metric is rated 1–4 (N/O = not observed and is left out of the average). Work, Growth and
              People are the averages of their metrics; Overall averages all seven. Levels: 3.5+ Exceeding,
              2.5+ Meeting, 1.5+ Developing, below that Needs support. Ranks compare submitted scorecards of
              the same team and week.
            </p>
          )}
        </div>
      </section>
    </div>
  );
}

// ─── Page ────────────────────────────────────────────────────────────────────

function InternDetail({ intern, week }: { intern: ScorecardListInternApi; week?: string }) {
  const cardRef: ScorecardRef = { internId: intern.id, teamId: intern.team_id, week };
  const detail = useQuery({
    queryKey: scorecardKeys.detail(cardRef),
    queryFn: () => fetchScorecard(cardRef),
  });

  if (detail.isPending) return <LoadingBlock label="Loading scorecard" />;
  if (detail.isError || !detail.data) {
    return (
      <ErrorBlock
        error={detail.error}
        onRetry={() => void detail.refetch()}
        noPermission={{ title: "No access", description: "You can only score interns on teams you lead." }}
      />
    );
  }
  return (
    <ScorecardEditor
      key={`${intern.id}:${intern.team_id}:${detail.data.week.start}`}
      detail={detail.data}
      cardRef={cardRef}
    />
  );
}

/**
 * Scorecard page for the V2 shell.
 * Header and summary stat cards span the full width; the intern list and the
 * "Tracked this week" review table sit side by side below them.
 */
export function ScorecardOverview() {
  const [week, setWeek] = useState<string | undefined>(undefined);
  const [weeksBack, setWeeksBack] = useState(0);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);

  const list = useQuery({
    queryKey: scorecardKeys.list(week),
    queryFn: () => fetchScorecards(week),
    placeholderData: keepPreviousData,
  });

  const pdf = useMutation({
    mutationFn: (intern: ScorecardListInternApi) =>
      downloadScorecardPdf(
        { internId: intern.id, teamId: intern.team_id, week },
        `scorecard-${list.data?.week.start ?? "week"}.pdf`
      ),
  });

  if (list.isPending) {
    return (
      <div className="fb-v2-scorecard @container/scorecard flex w-full min-w-0 flex-col gap-4">
        <LoadingBlock label="Loading scorecards" />
      </div>
    );
  }

  if (list.isError || !list.data) {
    return (
      <div className="fb-v2-scorecard @container/scorecard flex w-full min-w-0 flex-col gap-4">
        <ErrorBlock
          error={list.error}
          onRetry={() => void list.refetch()}
          noPermission={{
            ...LEAD_ONLY,
            description: "Scorecards are filled in by team leads for the interns on their teams.",
          }}
        />
      </div>
    );
  }

  const { interns, stats } = list.data;
  const weekInfo = list.data.week;
  const keyOf = (intern: ScorecardListInternApi) => `${intern.id}:${intern.team_id}`;
  const selected = interns.find((intern) => keyOf(intern) === selectedKey) ?? interns[0] ?? null;

  const STATS = [
    { value: stats.interns_to_score, label: "Interns to Score" },
    { value: stats.submitted, label: "Submitted" },
    { value: stats.drafts, label: "Drafts" },
    { value: stats.flags_raised, label: "Flags Raised" },
  ];

  function goToWeek(offset: -1 | 1) {
    const nextBack = weeksBack - offset;
    setWeeksBack(nextBack);
    setWeek(nextBack === 0 ? undefined : addDays(weekInfo.start, offset * 7));
    pdf.reset();
  }

  return (
    <div className="fb-v2-scorecard @container/scorecard flex w-full min-w-0 flex-col gap-4">
      <section
        className="flex flex-wrap items-center justify-between gap-x-6 gap-y-4 rounded-md border border-[var(--fb-v2-border)] bg-[var(--fb-v2-metric-bg)] px-6 py-5 max-[40rem]:p-4"
        aria-label="Intern scorecard"
      >
        <div className="min-w-0">
          <h2 className="m-0 text-2xl font-semibold leading-[1.2] text-[var(--fb-v2-heading)] max-[40rem]:text-xl">
            {selected ? selected.name : "No interns to score"}
          </h2>
          <p className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[0.8125rem] leading-[1.4] text-[var(--fb-v2-text-muted)]">
            {selected && (
              <>
                <span>{selected.hours} hours</span>
                <span aria-hidden="true">·</span>
                <span>{selected.rank ? `Rank #${selected.rank} in points` : "Not ranked yet"}</span>
                <span aria-hidden="true">·</span>
              </>
            )}
            <span>{weekInfo.label}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            className={BUTTON_CLASS}
            disabled={weeksBack >= MAX_WEEKS_BACK || list.isFetching}
            onClick={() => goToWeek(-1)}
          >
            <ChevronLeft size={14} strokeWidth={2.25} aria-hidden="true" />
            Previous week
          </button>
          {weeksBack > 0 && (
            <button
              type="button"
              className={BUTTON_CLASS}
              disabled={list.isFetching}
              onClick={() => goToWeek(1)}
            >
              Next week
              <ChevronRight size={14} strokeWidth={2.25} aria-hidden="true" />
            </button>
          )}
          <button
            type="button"
            className={PRIMARY_BUTTON_CLASS}
            disabled={!selected || pdf.isPending}
            onClick={() => selected && pdf.mutate(selected)}
          >
            <Download size={14} strokeWidth={2.25} aria-hidden="true" />
            {pdf.isPending ? "Exporting…" : "Export PDF"}
          </button>
        </div>
        {pdf.isError && (
          <p role="alert" className="m-0 w-full text-xs text-[var(--fb-v2-error)]">
            {apiErrorMessage(pdf.error, "Couldn't export the PDF.")}
          </p>
        )}
      </section>

      <div className="grid grid-cols-4 gap-3 @max-[44rem]/scorecard:grid-cols-2 @max-[22rem]/scorecard:grid-cols-1">
        {STATS.map((stat) => (
          <article
            key={stat.label}
            className="flex min-h-[117px] flex-col items-center justify-center gap-2 rounded-[5px] border border-[var(--fb-v2-border)] bg-[var(--fb-v2-metric-bg)] px-2 py-4 text-center"
          >
            <p className="text-[2rem] font-semibold leading-none tabular-nums text-[var(--fb-v2-heading)]">
              {stat.value}
            </p>
            <h3 className="m-0 text-xs font-medium leading-[1.3] text-[var(--fb-v2-text-muted)]">{stat.label}</h3>
          </article>
        ))}
      </div>

      <div className="grid min-w-0 grid-cols-[minmax(220px,264px)_minmax(0,1fr)] items-stretch gap-4 [&>*]:min-w-0 @max-[48rem]/scorecard:grid-cols-1">
        <aside
          className="flex flex-col gap-2 rounded-md border border-[var(--fb-v2-border)] bg-[var(--fb-v2-metric-bg)] p-3"
          aria-label="Interns"
        >
          <div className="flex items-center justify-between gap-2 px-1">
            <Link
              href="/leadership/teams"
              className="inline-flex h-8 cursor-pointer items-center justify-center gap-1 rounded-[5px] border border-[var(--fb-v2-accent)] bg-[var(--fb-v2-accent)] px-3 text-xs font-semibold leading-none text-[var(--fb-v2-on-accent)] transition-colors hover:border-[var(--fb-v2-accent-hover)] hover:bg-[var(--fb-v2-accent-hover)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]"
            >
              <Plus size={14} strokeWidth={2.5} aria-hidden="true" />
              Add Interns
            </Link>
            <span className="text-[0.6875rem] font-semibold uppercase leading-[1.3] tracking-[0.04em] text-[var(--fb-v2-text-muted)]">
              STATUS
            </span>
          </div>
          {interns.length === 0 ? (
            <p className="m-0 px-1 py-4 text-xs text-[var(--fb-v2-text-muted)]">
              No interns on your teams yet. Add interns to a team to score them.
            </p>
          ) : (
            <ul className="m-0 flex list-none flex-col gap-1 p-0">
              {interns.map((intern) => {
                const isSelected = selected !== null && keyOf(intern) === keyOf(selected);

                return (
                  <li key={keyOf(intern)}>
                    <button
                      type="button"
                      className={cn(
                        "flex w-full cursor-pointer items-center gap-2.5 rounded-[5px] border border-transparent bg-transparent p-2 text-left font-[inherit] transition-colors hover:bg-[var(--fb-v2-surface-raised)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]",
                        isSelected &&
                          "border-[var(--fb-v2-accent)] bg-[var(--fb-v2-accent-subtle)] hover:bg-[var(--fb-v2-accent-subtle)]"
                      )}
                      aria-current={isSelected ? "true" : undefined}
                      onClick={() => {
                        setSelectedKey(keyOf(intern));
                        pdf.reset();
                      }}
                    >
                      <span
                        className="inline-flex size-[34px] shrink-0 items-center justify-center rounded-full bg-[var(--fb-v2-text-muted)] text-xs font-semibold leading-none text-[var(--fb-v2-page-bg)]"
                        aria-hidden="true"
                      >
                        {getInitials(intern.name)}
                      </span>
                      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                        <span className="truncate text-[0.8125rem] font-semibold leading-[1.3] text-[var(--fb-v2-heading)]">
                          {intern.name}
                        </span>
                        <span className="truncate text-[0.6875rem] leading-[1.3] text-[var(--fb-v2-text-muted)]">
                          {intern.department}
                        </span>
                      </span>
                      <span
                        className={cn(
                          "shrink-0 whitespace-nowrap text-[0.625rem] font-semibold leading-none",
                          STATUS_TEXT[intern.status]
                        )}
                      >
                        {intern.status}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </aside>

        {selected ? (
          <InternDetail key={`${keyOf(selected)}:${week ?? "current"}`} intern={selected} week={week} />
        ) : (
          <p className="m-0 self-center text-center text-sm text-[var(--fb-v2-text-muted)]">
            Pick an intern to start their scorecard.
          </p>
        )}
      </div>
    </div>
  );
}
