"use client";

import { Check, ChevronLeft, Download, Flag, Plus } from "lucide-react";
import { useState } from "react";

import DataTable from "@/components/v2/DataTable";
import { cn } from "@/lib/utils";

const WEEK_RANGE = "Dec 1 – Dec 7, 2026";

const BUTTON_CLASS =
  "inline-flex h-9 cursor-pointer items-center justify-center gap-1.5 whitespace-nowrap rounded-[5px] border border-[var(--fb-v2-border)] bg-transparent px-3.5 text-[0.8125rem] font-medium leading-none text-[var(--fb-v2-text)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]";

const PRIMARY_BUTTON_CLASS = cn(
  BUTTON_CLASS,
  "border-[var(--fb-v2-accent)] bg-[var(--fb-v2-accent)] text-[var(--fb-v2-on-accent)] hover:border-[var(--fb-v2-accent-hover)] hover:bg-[var(--fb-v2-accent-hover)]"
);

const INPUT_CLASS =
  "h-9 w-full rounded-[5px] border border-[var(--fb-v2-input-border)] bg-[var(--fb-v2-input-bg)] px-3 font-[inherit] text-[0.8125rem] leading-none text-[var(--fb-v2-text)] placeholder:text-[var(--fb-v2-text-subtle)] focus:border-[var(--fb-v2-focus-ring)] focus:outline-none focus:ring-[3px] focus:ring-[var(--fb-v2-accent-subtle)]";

const FIELD_LABEL_CLASS = "text-xs font-semibold leading-[1.3] text-[var(--fb-v2-text-muted)]";

const SUMMARY_METRICS = ["Work", "Growth", "People"] as const;

const METRIC_FILL: Record<(typeof SUMMARY_METRICS)[number], string> = {
  Work: "w-3/4",
  Growth: "w-3/5",
  People: "w-[45%]",
};

type InternStatus = "Submitted" | "Draft" | "Not started";

type ScorecardIntern = {
  id: string;
  name: string;
  department: string;
  status: InternStatus;
  hours: number;
  rank: number | null;
};

const INTERNS: ScorecardIntern[] = [
  {
    id: "claudia",
    name: "Claudia Lopez",
    department: "Design",
    status: "Submitted",
    hours: 38,
    rank: 4,
  },
  {
    id: "maya",
    name: "Maya Patel",
    department: "AI & Data",
    status: "Submitted",
    hours: 41,
    rank: 2,
  },
  {
    id: "daniel",
    name: "Daniel Kim",
    department: "Data Science",
    status: "Draft",
    hours: 29,
    rank: 7,
  },
  {
    id: "lucas",
    name: "Lucas Silva",
    department: "Frontend",
    status: "Draft",
    hours: 20,
    rank: 11,
  },
  {
    id: "sofia",
    name: "Sofia Rossi",
    department: "Product Design",
    status: "Not started",
    hours: 0,
    rank: null,
  },
  {
    id: "omar",
    name: "Omar Haddad",
    department: "Data Analytics",
    status: "Not started",
    hours: 0,
    rank: null,
  },
  {
    id: "priya",
    name: "Priya Nair",
    department: "Automation",
    status: "Submitted",
    hours: 30,
    rank: 6,
  },
  {
    id: "noah",
    name: "Noah Weber",
    department: "Backend",
    status: "Submitted",
    hours: 26,
    rank: 9,
  },
];

const STATS = [
  { value: 12, label: "Interns to Score" },
  { value: 9, label: "Submitted" },
  { value: 2, label: "Drafts" },
  { value: 1, label: "Flags Raised" },
];

const TRACKED = [
  { id: "deliverables", metric: "Deliverables shipped", source: "FloBrain", value: "4" },
  { id: "hours", metric: "Hours logged", source: "Time tracker", value: "38h" },
  { id: "tasks", metric: "Tasks completed", source: "FloBrain", value: "14" },
  { id: "reviews", metric: "Code reviews", source: "GitHub", value: "6" },
  { id: "meetings", metric: "Meetings attended", source: "Calendar", value: "5" },
  { id: "flags", metric: "Flags raised", source: "QA board", value: "1" },
];

const STATUS_TEXT: Record<InternStatus, string> = {
  Submitted: "text-[var(--fb-v2-success)]",
  Draft: "text-[var(--fb-v2-warning)]",
  "Not started": "text-[var(--fb-v2-text-subtle)]",
};

type RatingOption = {
  value: string;
  label?: string;
  description?: string;
};

type RatingBlock = {
  id: string;
  title: string;
  question: string;
  options: RatingOption[];
};

type RatingSection = {
  id: string;
  title: string;
  meta?: string;
  blocks: RatingBlock[];
};

const RATING_SECTIONS: RatingSection[] = [
  {
    id: "work",
    title: "Work",
    blocks: [
      {
        id: "quality",
        title: "Quality of Work & deliverable Readiness",
        question: "Is the work accurate, complete and ready to use?",
        options: [
          {
            value: "1",
            label: "Developing Quality",
            description: "Work is progressing and benefits from additional guidance.",
          },
          {
            value: "2",
            label: "Functional Deliverable",
            description: "Work is usable after revisions or corrections.",
          },
          {
            value: "3",
            label: "Ready for Review",
            description: "Work is complete and requires only minor tweaks.",
          },
          {
            value: "4",
            label: "Ready to Deliver",
            description: "Work is polished, ready for use, and suitable as reference or re-use.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
      {
        id: "team-goals",
        title: "Contribution to Team Goals",
        question: "Did their work move the team's project forward?",
        options: [
          {
            value: "1",
            label: "Emerging Contribution",
            description: "Supports team through assigned tasks.",
          },
          {
            value: "2",
            label: "Supporting Progress",
            description: "Contributed to specific tasks and smaller deliverables.",
          },
          {
            value: "3",
            label: "Driving Progress",
            description: "Helped move key deliverables and team objective forward.",
          },
          {
            value: "4",
            label: "Significant Impact",
            description: "Made a meaningful difference in project outcomes.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
    ],
  },
  {
    id: "growth",
    title: "Growth",
    blocks: [
      {
        id: "initiative",
        title: "Initiative",
        question: "Do they find the next thing to do?",
        options: [
          {
            value: "1",
            label: "Responds to Direction",
            description: "Completes assigned work and follows established priorities.",
          },
          {
            value: "2",
            label: "Takes on Opportunities",
            description: "Takes on additional work when prompted or requested.",
          },
          {
            value: "3",
            label: "Self-Directed",
            description:
              "Identifies next steps within assigned responsibilities to move work forward.",
          },
          {
            value: "4",
            label: "Proactive Contributor",
            description: "Recognizes gaps, brings them forward and offers to take the work.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
      {
        id: "learning",
        title: "Learning and Growth",
        question: "Compared with their last scorecard",
        options: [
          {
            value: "1",
            label: "Needs Improvement",
            description: "Same gaps keep coming back despite previous feedback.",
          },
          {
            value: "2",
            label: "Developing",
            description: "Acknowledges feedback and applies some suggested improvements.",
          },
          {
            value: "3",
            label: "Proficient",
            description: "Consistently applies feedback and demonstrates improvement.",
          },
          {
            value: "4",
            label: "Advanced",
            description: "Learns new skills independently and applies them to new challenges.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
    ],
  },
  {
    id: "people",
    title: "People",
    meta: "avg #",
    blocks: [
      {
        id: "collaboration",
        title: "Collaboration",
        question: "How do they work with the team?",
        options: [
          {
            value: "1",
            label: "Disconnected from the team",
            description: "Works in isolation and frequently misses communication.",
          },
          {
            value: "2",
            label: "Participates when Prompted",
            description: "Cooperates when asked; needs prompting to coordinate.",
          },
          {
            value: "3",
            label: "Dependable Team Contributor",
            description: "Communicates effectively and provides clear, timely hand-offs.",
          },
          {
            value: "4",
            label: "Improves how the team works",
            description: "Actively strengthens team collaboration and helps others.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
      {
        id: "communication",
        title: "Communication",
        question: "Are their updates clear and on time?",
        options: [
          {
            value: "1",
            label: "Updates missing or late",
          },
          {
            value: "2",
            label: "Updates when asked",
          },
          {
            value: "3",
            label: "Clear, on-time updates",
          },
          {
            value: "4",
            label: "Updates others act on without follow-up",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
      {
        id: "mentorship",
        title: "Mentorship",
        question: "Do they help other interns learn?",
        options: [
          {
            value: "1",
            label: "Dismissive when asked for help",
          },
          {
            value: "2",
            label: "Helps when asked",
          },
          {
            value: "3",
            label: "Offers help without being asked",
          },
          {
            value: "4",
            label: "Teaches others; lifts the team's skills",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
    ],
  },
];

type Decision = "confirm" | "flag";

function getInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);

  if (words.length >= 2) {
    return `${words[0][0]}${words[1][0]}`.toUpperCase();
  }

  return words[0]?.slice(0, 2).toUpperCase() || "?";
}

/**
 * Scorecard page for the V2 shell.
 * Header and summary stat cards span the full width; the intern list and the
 * "Tracked this week" review table sit side by side below them.
 */
export function ScorecardOverview() {
  const [selectedId, setSelectedId] = useState(INTERNS[0].id);
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [ratings, setRatings] = useState<Record<string, string>>({});
  const [comments, setComments] = useState<Record<string, string>>({});
  const [strengths, setStrengths] = useState("");
  const [focus, setFocus] = useState("");

  const selectedIntern = INTERNS.find((intern) => intern.id === selectedId) ?? INTERNS[0];

  const setDecision = (id: string, decision: Decision) => {
    setDecisions((prev) => {
      const next = { ...prev };
      if (next[id] === decision) {
        delete next[id];
      } else {
        next[id] = decision;
      }
      return next;
    });
  };

  return (
    <div className="fb-v2-scorecard @container/scorecard flex w-full min-w-0 flex-col gap-4">
      <section
        className="flex flex-wrap items-center justify-between gap-x-6 gap-y-4 rounded-md border border-[var(--fb-v2-border)] bg-[var(--fb-v2-metric-bg)] px-6 py-5 max-[40rem]:p-4"
        aria-label="Intern scorecard"
      >
        <div className="min-w-0">
          <h2 className="m-0 text-2xl font-semibold leading-[1.2] text-[var(--fb-v2-heading)] max-[40rem]:text-xl">
            {selectedIntern.name}
          </h2>
          <p className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[0.8125rem] leading-[1.4] text-[var(--fb-v2-text-muted)]">
            <span>{selectedIntern.hours} hours</span>
            <span aria-hidden="true">·</span>
            <span>
              {selectedIntern.rank ? `Rank #${selectedIntern.rank} in points` : "Not ranked yet"}
            </span>
            <span aria-hidden="true">·</span>
            <span>{WEEK_RANGE}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button type="button" className={BUTTON_CLASS}>
            <ChevronLeft size={14} strokeWidth={2.25} aria-hidden="true" />
            Previous week
          </button>
          <button type="button" className={PRIMARY_BUTTON_CLASS}>
            <Download size={14} strokeWidth={2.25} aria-hidden="true" />
            Export PDF
          </button>
        </div>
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
            <h3 className="m-0 text-xs font-medium leading-[1.3] text-[var(--fb-v2-text-muted)]">
              {stat.label}
            </h3>
          </article>
        ))}
      </div>

      <div className="grid min-w-0 grid-cols-[minmax(220px,264px)_minmax(0,1fr)] items-stretch gap-4 [&>*]:min-w-0 @max-[48rem]/scorecard:grid-cols-1">
        <aside
          className="flex flex-col gap-2 rounded-md border border-[var(--fb-v2-border)] bg-[var(--fb-v2-metric-bg)] p-3"
          aria-label="Interns"
        >
          <div className="flex items-center justify-between gap-2 px-1">
            <button
              type="button"
              className="inline-flex h-8 cursor-pointer items-center justify-center gap-1 rounded-[5px] border border-[var(--fb-v2-accent)] bg-[var(--fb-v2-accent)] px-3 text-xs font-semibold leading-none text-[var(--fb-v2-on-accent)] transition-colors hover:border-[var(--fb-v2-accent-hover)] hover:bg-[var(--fb-v2-accent-hover)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]"
            >
              <Plus size={14} strokeWidth={2.5} aria-hidden="true" />
              Add Interns
            </button>
            <span className="text-[0.6875rem] font-semibold uppercase leading-[1.3] tracking-[0.04em] text-[var(--fb-v2-text-muted)]">
              STATUS
            </span>
          </div>
          <ul className="m-0 flex list-none flex-col gap-1 p-0">
            {INTERNS.map((intern) => {
              const isSelected = intern.id === selectedId;

              return (
                <li key={intern.id}>
                  <button
                    type="button"
                    className={cn(
                      "flex w-full cursor-pointer items-center gap-2.5 rounded-[5px] border border-transparent bg-transparent p-2 text-left font-[inherit] transition-colors hover:bg-[var(--fb-v2-surface-raised)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]",
                      isSelected &&
                        "border-[var(--fb-v2-accent)] bg-[var(--fb-v2-accent-subtle)] hover:bg-[var(--fb-v2-accent-subtle)]"
                    )}
                    aria-current={isSelected ? "true" : undefined}
                    onClick={() => setSelectedId(intern.id)}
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
        </aside>

        <div className="flex min-w-0 flex-col gap-4">
          <DataTable
            title="Tracked this week"
            headings={["Metric", "Source", "Value", "Confirm/Flag"]}
          >
            {TRACKED.map((row) => {
              const decision = decisions[row.id];

              return (
                <tr key={row.id}>
                  <td>{row.metric}</td>
                  <td>{row.source}</td>
                  <td>{row.value}</td>
                  <td>
                    <div className="flex flex-wrap gap-1.5">
                      <button
                        type="button"
                        className={cn(
                          "inline-flex h-7 cursor-pointer items-center gap-1 whitespace-nowrap rounded-[4px] border border-[var(--fb-v2-border)] bg-transparent px-2.5 text-xs font-bold leading-none text-[var(--fb-v2-text-muted)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] hover:text-[var(--fb-v2-text)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]",
                          decision === "confirm" &&
                            "border-[var(--fb-v2-success)] bg-[var(--fb-v2-success)] text-black hover:bg-[var(--fb-v2-success)] hover:text-black"
                        )}
                        aria-pressed={decision === "confirm"}
                        onClick={() => setDecision(row.id, "confirm")}
                      >
                        <Check size={12} strokeWidth={2.5} aria-hidden="true" />
                        Confirm
                      </button>
                      <button
                        type="button"
                        className={cn(
                          "inline-flex h-7 cursor-pointer items-center gap-1 whitespace-nowrap rounded-[4px] border border-[var(--fb-v2-border)] bg-transparent px-2.5 text-xs font-bold leading-none text-[var(--fb-v2-text-muted)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] hover:text-[var(--fb-v2-text)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]",
                          decision === "flag" &&
                            "border-[var(--fb-v2-error)] bg-[var(--fb-v2-error-subtle)] text-[var(--fb-v2-error)] hover:bg-[var(--fb-v2-error-subtle)] hover:text-[var(--fb-v2-error)]"
                        )}
                        aria-pressed={decision === "flag"}
                        onClick={() => setDecision(row.id, "flag")}
                      >
                        <Flag
                          size={12}
                          strokeWidth={2.5}
                          aria-hidden="true"
                          className="fill-white"
                        />
                        Flag
                      </button>
                    </div>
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
                {section.meta ? (
                  <span className="text-xs font-medium leading-[1.3] text-[var(--fb-v2-text-muted)]">
                    {section.meta}
                  </span>
                ) : null}
              </header>

              {section.blocks.map((block) => (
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
                  >
                    <div className="grid grid-cols-5 gap-2 @max-[44rem]/scorecard:grid-cols-[repeat(auto-fit,minmax(8rem,1fr))]">
                      {block.options.map((option) => {
                        const isSelected = ratings[block.id] === option.value;

                        return (
                          <label
                            key={option.value}
                            className={cn(
                              "flex min-h-[6.25rem] cursor-pointer flex-col items-start justify-start gap-1.5 rounded-[5px] border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface)] p-2.5 text-left text-[var(--fb-v2-text)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[var(--fb-v2-focus-ring)]",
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
                                setRatings((prev) => ({ ...prev, [block.id]: option.value }))
                              }
                              className="sr-only"
                            />
                            <span className="flex flex-wrap items-baseline gap-1.5">
                              <span className="text-[1.0625rem] font-bold leading-none">
                                {option.value === "no" ? "N/O" : option.value}
                              </span>
                              {option.label ? (
                                <span className="text-[0.8125rem] font-semibold leading-[1.2]">
                                  {option.label}
                                </span>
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
                    <span className={FIELD_LABEL_CLASS}>
                      Example or comment (required for a 1 or a 4)
                    </span>
                    <input
                      type="text"
                      className={INPUT_CLASS}
                      value={comments[block.id] ?? ""}
                      onChange={(event) =>
                        setComments((prev) => ({ ...prev, [block.id]: event.target.value }))
                      }
                      placeholder="Add a comment…"
                    />
                  </label>
                </div>
              ))}
            </section>
          ))}

          <section
            className="flex min-w-0 flex-col gap-3"
            aria-labelledby="scorecard-summary-title"
          >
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
                    #/4
                  </p>
                  <p className="mb-0 mt-1.5 text-xs leading-[1.3] text-[var(--fb-v2-success)]">
                    Level • # vs last
                  </p>
                </div>

                <div className="flex min-h-[3.25rem] min-w-[7rem] items-center justify-center rounded-md border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface)] px-3.5 py-2.5 text-center text-xs leading-[1.3] text-[var(--fb-v2-text-muted)]">
                  Trend: last 3 + this week
                </div>

                <ul className="m-0 flex min-w-0 list-none flex-col gap-3 p-0">
                  {SUMMARY_METRICS.map((metric) => (
                    <li
                      key={metric}
                      className="grid grid-cols-[3.5rem_minmax(0,1fr)_2.25rem] items-center gap-2.5"
                    >
                      <span className="text-[0.8125rem] leading-[1.3] text-[var(--fb-v2-text)]">
                        {metric}
                      </span>
                      <span
                        className="block h-2 overflow-hidden rounded-full bg-[var(--fb-v2-accent-subtle)]"
                        aria-hidden="true"
                      >
                        <span
                          className={cn(
                            "block h-full rounded-[inherit] bg-[var(--fb-v2-accent)]",
                            METRIC_FILL[metric]
                          )}
                        />
                      </span>
                      <span className="text-right text-xs font-semibold leading-[1.3] text-[var(--fb-v2-text-muted)]">
                        #/4
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="grid grid-cols-2 gap-3 @max-[44rem]/scorecard:grid-cols-1">
                <label className="flex min-w-0 flex-col gap-1.5">
                  <span className={FIELD_LABEL_CLASS}>Strengths this week</span>
                  <input
                    type="text"
                    className={INPUT_CLASS}
                    value={strengths}
                    onChange={(event) => setStrengths(event.target.value)}
                    placeholder="What should they keep doing?"
                  />
                </label>
                <label className="flex min-w-0 flex-col gap-1.5">
                  <span className={FIELD_LABEL_CLASS}>Focus for next week (required)</span>
                  <input
                    type="text"
                    className={INPUT_CLASS}
                    value={focus}
                    onChange={(event) => setFocus(event.target.value)}
                    placeholder="One or two specific things to work on"
                  />
                </label>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="m-0 text-xs leading-[1.4] text-[var(--fb-v2-warning)]">
                  Before you submit: rate every metric, confirm or flag every number, add a focus
                </p>

                <div className="flex flex-wrap items-center gap-2">
                  <button type="button" className={BUTTON_CLASS}>
                    Save Draft
                  </button>
                  <button type="button" className={PRIMARY_BUTTON_CLASS}>
                    Submit Scorecard
                  </button>
                </div>
              </div>

              <button
                type="button"
                className="cursor-pointer self-start rounded-sm border-0 bg-transparent p-0 text-xs leading-[1.3] text-[var(--fb-v2-text-muted)] underline hover:text-[var(--fb-v2-text)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]"
              >
                How scoring works
              </button>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
