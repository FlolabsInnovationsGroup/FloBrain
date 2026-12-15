import { Check, Lock, Plus, UserPlus } from "lucide-react";

import { cn } from "@/lib/utils";

import type {
  BadgeRingTone,
  LeaderboardOverviewData,
  TextTone,
  TrackedStatus,
} from "./mockData";

import "./leaderboard.css";

const numberFormatter = new Intl.NumberFormat("en-US");

function formatNumber(value: number): string {
  return numberFormatter.format(value);
}

function getRankTone(rank: number): "gold" | "silver" | "bronze" | null {
  if (rank === 1) return "gold";
  if (rank === 2) return "silver";
  if (rank === 3) return "bronze";
  return null;
}

function getBadgeRingClass(tone: BadgeRingTone): string {
  return `lb-ring-${tone}`;
}

function getTextToneClass(tone: TextTone): string {
  return `lb-text-${tone}`;
}

function getTrackedStatusLabel(status: TrackedStatus): string {
  if (status === "confirmed") return "Lead confirmed";
  if (status === "flagged") return "Lead flagged a mistake";
  return "Open, waiting on lead";
}

type ProgressBarProps = {
  percent: number;
  label: string;
  valueText?: string;
  variant?: "default" | "thin-accent";
};

function ProgressBar({ percent, label, valueText, variant = "default" }: ProgressBarProps) {
  const clamped = Math.max(0, Math.min(100, percent));

  return (
    <span
      className={cn(
        "lb-progress",
        variant === "thin-accent" && "lb-progress-thin-accent"
      )}
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(percent)}
      aria-valuetext={valueText ?? `${Math.round(percent)}%`}
    >
      <span className="lb-progress-fill" style={{ width: `${clamped}%` }} />
    </span>
  );
}

function TrackedStatusIcon({ status }: { status: TrackedStatus }) {
  if (status === "confirmed") {
    return (
      <span className="lb-status-icon lb-status-confirmed" aria-hidden="true">
        <Check size={14} strokeWidth={3} />
      </span>
    );
  }

  if (status === "flagged") {
    return (
      <span className="lb-status-icon lb-status-flagged" aria-hidden="true">
        !
      </span>
    );
  }

  return <span className="lb-status-icon lb-status-open" aria-hidden="true" />;
}

function SectionHead({
  id,
  title,
  meta,
}: {
  id: string;
  title: string;
  meta: string;
}) {
  return (
    <header className="lb-panel-head">
      <h3 id={id} className="lb-section-title">
        {title}
      </h3>
      <span className="lb-section-meta">{meta}</span>
    </header>
  );
}

function InitialAvatar({
  initials,
  tone,
  size = 36,
}: {
  initials: string;
  tone: string;
  size?: 22 | 32 | 36;
}) {
  return (
    <span
      className={cn("lb-avatar", `lb-avatar-${size}`, `lb-tone-${tone}`)}
      aria-hidden="true"
    >
      {initials}
    </span>
  );
}

export function LeaderboardOverview({ data }: { data: LeaderboardOverviewData }) {
  const {
    intern,
    tracked,
    internshipProgress,
    engagement,
    leadReview,
    teamRankings,
    challenges,
    learning,
    badges,
    floCash,
    scoreGuide,
    recognition,
    nomination,
    floLabs,
  } = data;

  return (
    <main className="fb-v2-leaderboard" aria-labelledby="lb-title">
      <div className="lb-inner">
        <nav className="lb-tabs" aria-label="Leaderboard views">
          {data.tabs.map((tab) => {
            const isActive = tab.id === data.activeTabId;

            return (
              <button
                key={tab.id}
                type="button"
                className="lb-tab"
                aria-current={isActive ? "page" : undefined}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>

        <div className="lb-frame">
          <div className="lb-top">
            <header className="lb-page-header">
              <div className="lb-title-row">
                <h2 id="lb-title" className="lb-page-title">
                  Intern Leaderboard
                </h2>
                <span className="lb-status-badge">{intern.statusLabel}</span>
              </div>
              <p className="lb-meta-row">
                <span>{intern.name}</span>
                <span className="lb-meta-sep" aria-hidden="true" />
                <span>Team: {intern.team}</span>
                <span className="lb-meta-sep" aria-hidden="true" />
                <span>Lead: {intern.lead}</span>
                <span className="lb-meta-sep" aria-hidden="true" />
                <span>As of Date: {intern.asOfDate}</span>
              </p>
            </header>

            <section className="lb-stats" aria-label="Leaderboard summary">
              {data.statCards.map((card) => {
                const isRingCard = card.ringPercent !== undefined;

                return (
                  <article
                    key={card.id}
                    className={cn("lb-stat-card", isRingCard && "lb-stat-card-ring")}
                  >
                    {isRingCard ? (
                      <span className="lb-hours-ring" aria-hidden="true">
                        <svg viewBox="0 0 64 64" focusable="false">
                          <circle
                            className="lb-hours-ring-track"
                            cx="32"
                            cy="32"
                            r="25"
                          />
                          <g className="lb-hours-ring-ticks">
                            <line x1="32" y1="1.5" x2="32" y2="9" />
                            <line x1="62.5" y1="32" x2="55" y2="32" />
                            <line x1="32" y1="62.5" x2="32" y2="55" />
                            <line x1="1.5" y1="32" x2="9" y2="32" />
                          </g>
                        </svg>
                      </span>
                    ) : null}
                    <div className="lb-stat-copy">
                      <h3 className="lb-stat-label">{card.label}</h3>
                      <p className="lb-stat-value">{card.value}</p>
                      <p
                        className={cn(
                          "lb-stat-note",
                          card.noteTone === "success" && "lb-text-success"
                        )}
                      >
                        {card.note}
                      </p>
                    </div>
                  </article>
                );
              })}
            </section>
          </div>

          <div className="lb-twin">
            <section
              className="lb-panel lb-tracked-panel"
              aria-labelledby="lb-tracked-title"
            >
              <SectionHead id="lb-tracked-title" title="Tracked This Week" meta={tracked.meta} />
              <div className="lb-table-scroll lb-tracked-scroll">
                <table className="lb-tracked-table">
                  <caption className="lb-visually-hidden">Tracked This Week</caption>
                  <thead>
                    <tr>
                      <th scope="col">
                        <span className="lb-visually-hidden">Metric</span>
                      </th>
                      <th scope="col">
                        <span className="lb-visually-hidden">Source</span>
                      </th>
                      <th scope="col">
                        <span className="lb-visually-hidden">Progress</span>
                      </th>
                      <th scope="col">
                        <span className="lb-visually-hidden">Value</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {tracked.rows.map((row) => (
                      <tr key={row.id}>
                        <th scope="row">
                          <span className="lb-tracked-metric">
                            <TrackedStatusIcon status={row.status} />
                            <span className="lb-tracked-label">{row.label}</span>
                            <span className="lb-visually-hidden">
                              {getTrackedStatusLabel(row.status)}
                            </span>
                          </span>
                        </th>
                        <td className="lb-tracked-source">{row.source}</td>
                        <td>
                          <ProgressBar
                            percent={row.percent}
                            label={`${row.label} progress`}
                            valueText={row.value}
                          />
                        </td>
                        <td className="lb-tracked-value">{row.value}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="lb-legend">{tracked.legend}</p>
            </section>

            <section className="lb-panel lb-internship-panel" aria-labelledby="lb-internship-title">
              <SectionHead
                id="lb-internship-title"
                title="Internship Progress"
                meta={internshipProgress.meta}
              />
              <div className="lb-progress-summary">
                <p className="lb-hours-line">
                  <strong>{formatNumber(internshipProgress.hoursLogged)}</strong>
                  <span>/ {formatNumber(internshipProgress.hoursTotal)} hours logged</span>
                </p>
                <span className="lb-blue-pill">{internshipProgress.milestonesSummary}</span>
              </div>
              <div className="lb-timeline-wrap">
                <ol className="lb-timeline" aria-label="Internship hour milestones">
                  {internshipProgress.milestones.map((milestone) => (
                    <li
                      key={milestone.id}
                      className="lb-timeline-item"
                      data-state={milestone.state}
                    >
                      <span className="lb-timeline-node" aria-hidden="true">
                        {milestone.state === "complete" ? (
                          <Check size={14} strokeWidth={3} />
                        ) : null}
                      </span>
                      <span className="lb-timeline-hours">{milestone.hours}</span>
                      <span className="lb-timeline-date">{milestone.date}</span>
                      <span className="lb-visually-hidden">{milestone.state}</span>
                    </li>
                  ))}
                </ol>
              </div>
              <p className="lb-progress-note">{internshipProgress.note}</p>
            </section>
          </div>

          <div className="lb-twin">
            <section
              className="lb-panel lb-engagement-panel"
              aria-labelledby="lb-engagement-title"
            >
              <SectionHead
                id="lb-engagement-title"
                title="Engagement Rankings"
                meta={engagement.meta}
              />

              <ol className="lb-podium" aria-label="Top three interns">
                {engagement.podium.map((entry) => {
                  const medal = getRankTone(entry.rank);

                  return (
                    <li
                      key={entry.rank}
                      className="lb-podium-card"
                      data-rank={entry.rank}
                    >
                      <span
                        className={cn("lb-podium-rank", medal && `lb-medal-${medal}`)}
                        aria-hidden="true"
                      >
                        {entry.rank}
                      </span>
                      <span className="lb-visually-hidden">Rank {entry.rank}</span>
                      <InitialAvatar initials={entry.initials} tone={entry.tone} size={36} />
                      <span className="lb-podium-name">{entry.name}</span>
                      <span className="lb-podium-points">
                        {formatNumber(entry.points)} pts
                      </span>
                    </li>
                  );
                })}
              </ol>

              <div className="lb-table-scroll">
                <table className="lb-rank-table lb-engagement-table">
                  <caption className="lb-visually-hidden">Engagement Rankings</caption>
                  <thead>
                    <tr>
                      <th scope="col" className="lb-col-rank">
                        Rank
                      </th>
                      <th scope="col">
                        <span className="lb-visually-hidden">Intern</span>
                      </th>
                      <th scope="col">Team</th>
                      <th scope="col">Week</th>
                      <th scope="col" className="lb-col-points">
                        Points
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {engagement.rankings.map((row) => (
                      <tr key={row.id} className={row.isCurrentUser ? "lb-highlight-row" : undefined}>
                        <td className="lb-col-rank">{row.rank}</td>
                        <th scope="row">
                          <span className="lb-intern-cell">
                            <InitialAvatar initials={row.initials} tone={row.tone} size={22} />
                            <span className="lb-intern-name">{row.name}</span>{" "}
                            {row.isCurrentUser ? (
                              <span className="lb-you-badge">YOU</span>
                            ) : null}
                          </span>
                        </th>
                        <td className="lb-engagement-team">{row.team}</td>
                        <td className="lb-week-points">+{formatNumber(row.weekPoints)}</td>
                        <td className="lb-col-points lb-points-cell">
                          {formatNumber(row.points)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <button type="button" className="lb-outline-button lb-show-all-button">
                {engagement.showAllLabel}
              </button>
            </section>

            <section className="lb-panel lb-lead-panel" aria-labelledby="lb-lead-review-title">
              <SectionHead
                id="lb-lead-review-title"
                title="Lead Review"
                meta={leadReview.meta}
              />

              <div className="lb-lead-summary">
                <div>
                  <p className="lb-lead-overall">
                    <strong>{leadReview.overallScore.toFixed(1)}</strong>
                    <span>/ {leadReview.overallScale} overall this week</span>
                  </p>
                  <p className="lb-lead-summary-note">{leadReview.summaryNote}</p>
                </div>
                <div className="lb-lead-history">
                  <span className="lb-mini-label">{leadReview.historyLabel}</span>
                  <span className="lb-history-scores">
                    {leadReview.historyScores.map((score) => score.toFixed(1)).join(" · ")}
                  </span>
                  <span className="lb-history-trend">{leadReview.trendLabel}</span>
                </div>
              </div>

              <div className="lb-lead-sections">
                {leadReview.sections.map((section) => (
                  <div key={section.id} className="lb-lead-section">
                    <p className="lb-mini-label">{section.label}</p>
                    <ul className="lb-rating-list">
                      {section.items.map((item) => (
                        <li key={item.id} className="lb-rating-row">
                          <span className="lb-rating-label">{item.label}</span>
                          <span
                            className="lb-rating-dots"
                            role="img"
                            aria-label={`${item.score} of 4 rated`}
                          >
                            {Array.from({ length: 4 }).map((_, index) => (
                              <span
                                key={index}
                                className={cn(
                                  "lb-rating-dot",
                                  item.score === 0
                                    ? "lb-dot-empty"
                                    : index < item.score
                                      ? "lb-dot-filled"
                                      : "lb-dot-muted"
                                )}
                              />
                            ))}
                          </span>
                          <span
                            className={cn(
                              "lb-rating-status",
                              getTextToneClass(item.statusTone)
                            )}
                          >
                            {item.status}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>

              <div className="lb-lead-divider" aria-hidden="true" />

              <div className="lb-lead-note">
                <p className="lb-mini-label">{leadReview.strengthsLabel}</p>
                <p className="lb-lead-note-text">{leadReview.strengths}</p>
              </div>
              <div className="lb-lead-note">
                <p className="lb-mini-label">{leadReview.focusLabel}</p>
                <p className="lb-lead-note-text">{leadReview.focus}</p>
              </div>

              <button type="button" className="lb-outline-button lb-score-guide-button">
                {leadReview.scoreGuideLabel}
              </button>
            </section>
          </div>

          <section className="lb-panel lb-team-panel" aria-labelledby="lb-team-rankings-title">
            <SectionHead
              id="lb-team-rankings-title"
              title="Team Rankings"
              meta={teamRankings.meta}
            />
            <div className="lb-table-scroll">
              <table className="lb-rank-table lb-team-table">
                <caption className="lb-visually-hidden">Team Rankings</caption>
                <thead>
                  <tr>
                    <th scope="col" className="lb-col-rank">
                      Rank
                    </th>
                    <th scope="col">Team</th>
                    <th scope="col">Project Milestones</th>
                    <th scope="col">Avg per Intern</th>
                    <th scope="col" className="lb-col-points">
                      Team Points
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {teamRankings.rows.map((team) => {
                    const milestonePercent = Math.round(
                      (team.milestoneCurrent / team.milestoneTotal) * 100
                    );
                    const medal = getRankTone(team.rank);

                    return (
                      <tr key={team.id} className={team.isCurrentTeam ? "lb-highlight-row" : undefined}>
                        <td className="lb-col-rank lb-team-rank-cell">
                          <span
                            className={cn("lb-team-rank", medal && `lb-medal-${medal}`)}
                          >
                            {team.rank}
                          </span>
                        </td>
                        <th scope="row">
                          <span className="lb-team-cell">
                            <span
                              className={cn("lb-team-dot", `lb-tone-${team.tone}`)}
                              aria-hidden="true"
                            />
                            <span className="lb-team-copy">
                              <span className="lb-team-name-line">
                                <span className="lb-team-name">{team.name}</span>{" "}
                                {team.isCurrentTeam ? (
                                  <span className="lb-you-badge">
                                    {teamRankings.currentTeamLabel}
                                  </span>
                                ) : null}
                              </span>
                              <span className="lb-team-count">
                                {team.internCount} interns
                              </span>
                            </span>
                          </span>
                        </th>
                        <td>
                          <span className="lb-milestone-cell">
                            <ProgressBar
                              percent={milestonePercent}
                              label={`${team.name} project milestones`}
                              valueText={`${team.milestoneCurrent} of ${team.milestoneTotal}`}
                            />
                            <span className="lb-milestone-label">
                              {team.milestoneCurrent} of {team.milestoneTotal}
                            </span>
                          </span>
                        </td>
                        <td className="lb-team-avg">
                          {formatNumber(team.averagePoints)}
                        </td>
                        <td className="lb-col-points lb-points-cell">
                          {formatNumber(team.teamPoints)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className="lb-panel-footnote">{teamRankings.footnote}</p>
          </section>

          <div className="lb-twin">
            <section className="lb-panel lb-challenges-panel" aria-labelledby="lb-challenges-title">
              <SectionHead
                id="lb-challenges-title"
                title="Upcoming Challenges"
                meta={challenges.meta}
              />
              <ul className="lb-challenge-list">
                {challenges.items.map((item) => (
                  <li key={item.id} className="lb-challenge-card">
                    <div className="lb-challenge-copy">
                      <p className="lb-challenge-title">{item.title}</p>
                      <p className="lb-challenge-description">{item.description}</p>
                    </div>
                    <div className="lb-challenge-progress">
                      <span className="lb-challenge-count">
                        {item.current} of {item.total}
                      </span>
                      <ProgressBar
                        percent={item.percent}
                        label={`${item.title} progress`}
                        valueText={`${item.current} of ${item.total}`}
                      />
                    </div>
                    <div className="lb-challenge-reward">
                      <span className="lb-challenge-bonus">+{item.bonus}</span>
                      <span className="lb-challenge-ends">{item.ends}</span>
                    </div>
                  </li>
                ))}
              </ul>
            </section>

            <section className="lb-panel lb-learning-panel" aria-labelledby="lb-learning-title">
              <SectionHead id="lb-learning-title" title="Learning" meta={learning.meta} />
              <ul className="lb-learning-stats">
                {learning.stats.map((stat) => (
                  <li key={stat.id}>
                    <span className="lb-learning-value">{stat.value}</span>
                    <span className="lb-learning-label">{stat.label}</span>
                  </li>
                ))}
              </ul>
              <ul className="lb-module-list">
                {learning.modules.map((module) => (
                  <li key={module.id} className="lb-module-row" data-state={module.state}>
                    <span className="lb-module-icon" aria-hidden="true">
                      {module.state === "complete" ? <Check size={11} strokeWidth={3} /> : null}
                    </span>
                    <span className="lb-module-title">
                      <span className="lb-visually-hidden">{module.state}: </span>
                      {module.title}
                    </span>
                    <span className="lb-module-hours">
                      {module.hours ?? "-"}
                    </span>
                    <span className="lb-module-points">
                      {module.points !== undefined ? `+${module.points}` : "-"}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          </div>

          <section className="lb-panel lb-badges-panel" aria-labelledby="lb-badges-title">
            <SectionHead id="lb-badges-title" title="Badges" meta={badges.meta} />
            <ul className="lb-badges-grid">
              {badges.items.map((badge) => {
                const progressPercent = badge.progress
                  ? Math.round((badge.progress.current / badge.progress.total) * 100)
                  : null;

                return (
                  <li key={badge.id} className="lb-badge-item">
                    <span
                      className={cn(
                        "lb-badge-medallion",
                        badge.earned && "lb-badge-medallion-earned",
                        getBadgeRingClass(badge.ringTone)
                      )}
                      aria-hidden="true"
                    >
                      {badge.earned ? (
                        <Check size={22} strokeWidth={3} />
                      ) : (
                        <Lock size={19} strokeWidth={1.8} />
                      )}
                    </span>
                    <span className="lb-badge-name">{badge.name}</span>
                    <span
                      className={cn(
                        "lb-badge-bonus",
                        badge.earned ? "lb-text-success" : "lb-badge-bonus-locked"
                      )}
                    >
                      +{badge.bonus}
                    </span>
                    {badge.earned ? (
                      <span className="lb-badge-earned">Earned</span>
                    ) : (
                      <span className="lb-badge-progress">
                        {badge.progress && progressPercent !== null ? (
                          <>
                            <ProgressBar
                              percent={progressPercent}
                              label={`${badge.name} progress`}
                              valueText={`${badge.progress.current} of ${badge.progress.total}`}
                              variant="thin-accent"
                            />
                            <span className="lb-badge-ratio">
                              {badge.progress.current} / {badge.progress.total}
                            </span>
                          </>
                        ) : null}
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
          </section>

          <div className="lb-twin">
            <section className="lb-panel lb-flocash-panel" aria-labelledby="lb-flocash-title">
              <SectionHead id="lb-flocash-title" title="FloCash Rewards" meta={floCash.meta} />
              <div className="lb-flocash-balance">
                <span className="lb-flocash-coin" aria-hidden="true">
                  ƒ
                </span>
                <div>
                  <p className="lb-flocash-amount">{formatNumber(floCash.balance)}</p>
                  <p className="lb-flocash-label">{floCash.balanceLabel}</p>
                </div>
              </div>
              <p className="lb-flocash-section-label">{floCash.earningsLabel}</p>
              <ul className="lb-flocash-earnings">
                {floCash.earnings.map((earning) => (
                  <li key={earning.id}>
                    <span>{earning.label}</span>
                    <span className="lb-flocash-earned-amount">ƒ+{earning.amount}</span>
                  </li>
                ))}
              </ul>
              <p className="lb-flocash-section-label">{floCash.redeemLabel}</p>
              <ul className="lb-reward-grid">
                {floCash.rewards.map((reward) => (
                  <li key={reward.id} className="lb-reward-item">
                    <span className="lb-reward-name">{reward.name}</span>
                    <span className="lb-reward-cost">ƒ{reward.cost}</span>
                  </li>
                ))}
              </ul>
            </section>

            <section className="lb-panel lb-score-panel" aria-labelledby="lb-score-guide-title">
              <SectionHead id="lb-score-guide-title" title="Score Guide" meta={scoreGuide.meta} />
              <ul className="lb-score-list">
                {scoreGuide.rules.map((rule) => (
                  <li key={rule.id}>
                    <span>{rule.label}</span>
                    <span className="lb-score-points">+{rule.points}</span>
                  </li>
                ))}
              </ul>
            </section>
          </div>

          <section className="lb-panel lb-recognition-panel" aria-labelledby="lb-recognition-title">
            <SectionHead id="lb-recognition-title" title="Peer Recognition Wall" meta={recognition.meta} />
            <ul className="lb-recognition-grid">
              {recognition.cards.map((card) => (
                <li key={card.id} className="lb-recognition-card">
                  <div className="lb-recognition-head">
                    <InitialAvatar initials={card.initials} tone={card.tone} size={32} />
                    <div className="lb-recognition-person">
                      <p className="lb-recognition-name">{card.name}</p>
                      <p className="lb-recognition-headline">{card.headline}</p>
                    </div>
                  </div>
                  <p className="lb-recognition-quote">{card.quote}</p>
                  <p className="lb-recognition-footer">Nominated by {card.nominatedBy}</p>
                </li>
              ))}
            </ul>
          </section>

          <section className="lb-panel lb-nomination-panel" aria-labelledby="lb-nomination-title">
            <span className="lb-nomination-icon" aria-hidden="true">
              <UserPlus size={24} strokeWidth={2} />
            </span>
            <div className="lb-nomination-copy">
              <h3 id="lb-nomination-title" className="lb-nomination-title">
                {nomination.title}
              </h3>
              <p className="lb-nomination-description">{nomination.description}</p>
            </div>
            <button type="button" className="lb-primary-button">
              <Plus size={16} strokeWidth={2.4} aria-hidden="true" />
              {nomination.ctaLabel}
            </button>
          </section>

          <section className="lb-commissions" aria-labelledby="lb-flolabs-title">
            <header className="lb-commissions-head">
              <div className="lb-commissions-title-row">
                <h3 id="lb-flolabs-title" className="lb-section-title">
                  {floLabs.title}
                </h3>
                <span className="lb-coming-soon">{floLabs.badgeLabel}</span>
              </div>
              <span className="lb-section-meta">{floLabs.meta}</span>
            </header>
            <p className="lb-commissions-description">{floLabs.description}</p>
            <div className="lb-table-scroll">
              <table className="lb-commissions-table">
                <caption className="lb-visually-hidden">{floLabs.title}</caption>
                <thead>
                  <tr>
                    <th scope="col" className="lb-commission-col-rank">
                      Rank
                    </th>
                    <th scope="col">Name</th>
                    <th scope="col">Leads</th>
                    <th scope="col">Sales</th>
                    <th scope="col">Commission Earned</th>
                  </tr>
                </thead>
                <tbody>
                  {floLabs.rows.map((row) => (
                    <tr key={row.id}>
                      <td className="lb-commission-rank">{row.rank}</td>
                      <th scope="row">
                        <span className="lb-intern-cell">
                          <InitialAvatar initials={row.initials} tone={row.tone} size={22} />
                          <span className="lb-commission-name">{row.name}</span>
                        </span>
                      </th>
                      <td className="lb-commission-value">-</td>
                      <td className="lb-commission-value">-</td>
                      <td className="lb-commission-value">-</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}
