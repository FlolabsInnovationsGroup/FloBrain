"use client";

import { Search } from "lucide-react";
import { useMemo, useState } from "react";

import { cn } from "@/lib/utils";

import {
  InitialAvatar,
  ProgressBar,
  formatNumber,
  getRankTone,
} from "./primitives";
import type { LeaderboardRankingsData } from "./mockData";

function RankDelta({ delta }: { delta: number }) {
  if (delta === 0) {
    return (
      <span className="lb-rank-delta lb-rank-delta-flat">
        <span aria-hidden="true">–</span>
        <span className="lb-visually-hidden">No change</span>
      </span>
    );
  }

  const movedUp = delta > 0;
  const amount = Math.abs(delta);
  const placeLabel = `${amount} ${amount === 1 ? "place" : "places"}`;

  return (
    <span
      className={cn(
        "lb-rank-delta",
        movedUp ? "lb-rank-delta-up" : "lb-rank-delta-down"
      )}
    >
      <svg width="6" height="5" viewBox="0 0 6 5" aria-hidden="true" focusable="false">
        {movedUp ? (
          <path d="M3 0L6 5H0Z" fill="currentColor" />
        ) : (
          <path d="M3 5L0 0H6Z" fill="currentColor" />
        )}
      </svg>
      <span aria-hidden="true">{amount}</span>
      <span className="lb-visually-hidden">
        {movedUp ? `Up ${placeLabel}` : `Down ${placeLabel}`}
      </span>
    </span>
  );
}

function DeltaGlyph({ up }: { up: boolean }) {
  return (
    <svg width="7" height="6" viewBox="0 0 6 5" aria-hidden="true" focusable="false">
      {up ? (
        <path d="M3 0L6 5H0Z" fill="currentColor" />
      ) : (
        <path d="M3 5L0 0H6Z" fill="currentColor" />
      )}
    </svg>
  );
}

export function RankingsView({ data }: { data: LeaderboardRankingsData }) {
  const [periodId, setPeriodId] = useState(data.activePeriodId);
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);

  const filteredRows = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return data.rows;
    return data.rows.filter(
      (row) =>
        row.name.toLowerCase().includes(normalized) ||
        row.team.toLowerCase().includes(normalized)
    );
  }, [data.rows, query]);

  const totalPages = Math.max(1, Math.ceil(filteredRows.length / data.pageSize));
  const currentPage = Math.min(page, totalPages);
  const startIndex = (currentPage - 1) * data.pageSize;
  const pageRows = filteredRows.slice(startIndex, startIndex + data.pageSize);
  const showingStart = filteredRows.length === 0 ? 0 : startIndex + 1;
  const showingEnd = startIndex + pageRows.length;

  const { position, pointsByWeek } = data;
  const maxPoints = Math.max(...pointsByWeek.weeks.map((week) => week.points), 1);
  const positionDeltaUp = position.rankDelta >= 0;

  return (
    <div className="lb-rankings-view" id="lb-panel-rankings">
      <section className="lb-surface lb-rankings-panel" aria-labelledby="lb-rankings-title">
        <header className="lb-rankings-head">
          <h3 id="lb-rankings-title" className="lb-view-title">
            {data.title}
          </h3>
          <span className="lb-rankings-meta">{data.meta}</span>
        </header>

        <div className="lb-rankings-toolbar">
          <div className="lb-chip-row" role="group" aria-label="Ranking period">
            {data.periods.map((period) => {
              const isActive = period.id === periodId;
              return (
                <button
                  key={period.id}
                  type="button"
                  className="lb-chip"
                  aria-pressed={isActive}
                  onClick={() => setPeriodId(period.id)}
                >
                  {period.label}
                </button>
              );
            })}
          </div>

          <label className="lb-search">
            <Search size={15} strokeWidth={2} aria-hidden="true" />
            <span className="lb-visually-hidden">Search interns</span>
            <input
              type="search"
              value={query}
              placeholder={data.searchPlaceholder}
              onChange={(event) => {
                setQuery(event.target.value);
                setPage(1);
              }}
            />
          </label>
        </div>

        <div className="lb-table-scroll">
          <table className="lb-rank-table lb-rankings-table">
            <caption className="lb-visually-hidden">{data.title}</caption>
            <thead>
              <tr>
                <th scope="col" className="lb-rankings-col-rank">
                  Rank
                </th>
                <th scope="col">Intern</th>
                <th scope="col" className="lb-rankings-col-team">
                  Team
                </th>
                <th scope="col" className="lb-rankings-col-badges">
                  Badges
                </th>
                <th scope="col" className="lb-rankings-col-week">
                  This Week
                </th>
                <th scope="col" className="lb-col-points lb-rankings-col-points">
                  Points
                </th>
              </tr>
            </thead>
            <tbody>
              {pageRows.map((row) => {
                const medal = getRankTone(row.rank);
                return (
                  <tr
                    key={row.id}
                    className={row.isCurrentUser ? "lb-highlight-row" : undefined}
                    aria-current={row.isCurrentUser ? "true" : undefined}
                  >
                    <td className="lb-col-rank lb-rankings-rank-cell">
                      <span className="lb-rank-cell">
                        {medal ? (
                          <span
                            className={cn("lb-rank-medal", `lb-medal-${medal}`)}
                            aria-hidden="true"
                          >
                            {row.rank}
                          </span>
                        ) : (
                          <span className="lb-rank-number" aria-hidden="true">
                            {row.rank}
                          </span>
                        )}
                        <span className="lb-visually-hidden">Rank {row.rank}</span>
                        <RankDelta delta={row.rankDelta} />
                      </span>
                    </td>
                    <th scope="row">
                      <span className="lb-intern-cell">
                        <InitialAvatar initials={row.initials} tone={row.tone} size={28} />
                        <span className="lb-intern-name">{row.name}</span>
                        {row.isCurrentUser ? (
                          <span className="lb-you-badge">YOU</span>
                        ) : null}
                      </span>
                    </th>
                    <td className="lb-rankings-team">{row.team}</td>
                    <td className="lb-rankings-badges">
                      {row.badgesEarned} of {row.badgesTotal}
                    </td>
                    <td className="lb-week-points">+{formatNumber(row.weekPoints)}</td>
                    <td className="lb-col-points lb-points-cell">
                      {formatNumber(row.points)}
                    </td>
                  </tr>
                );
              })}
              {pageRows.length === 0 ? (
                <tr>
                  <td colSpan={6} className="lb-rankings-empty">
                    No interns match “{query}”.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>

        <footer className="lb-rankings-foot">
          <span className="lb-showing">
            Showing {showingStart}–{showingEnd} of {filteredRows.length}
          </span>
          <div className="lb-pager">
            <button
              type="button"
              className="lb-outline-button lb-pager-prev"
              disabled={currentPage <= 1}
              onClick={() => setPage((value) => Math.max(1, value - 1))}
            >
              {data.previousLabel}
            </button>
            <button
              type="button"
              className="lb-primary-button lb-pager-next"
              disabled={currentPage >= totalPages}
              onClick={() => setPage((value) => Math.min(totalPages, value + 1))}
            >
              {data.nextLabel}
            </button>
          </div>
        </footer>
      </section>

      <aside className="lb-rankings-side">
        <section className="lb-surface lb-position-panel" aria-labelledby="lb-position-title">
          <h3 id="lb-position-title" className="lb-view-title">
            {position.title}
          </h3>
          <div className="lb-position-rank-row">
            <p className="lb-position-rank">
              <span aria-hidden="true">#{position.rank}</span>
              <span className="lb-visually-hidden">Rank {position.rank}</span>
            </p>
            <div className="lb-position-rank-copy">
              <span className="lb-position-total">of {position.totalInterns} interns</span>
              <span
                className={cn(
                  "lb-position-delta",
                  positionDeltaUp ? "lb-position-delta-up" : "lb-position-delta-down"
                )}
              >
                <DeltaGlyph up={positionDeltaUp} />
                <span>{position.rankDeltaLabel}</span>
              </span>
            </div>
          </div>

          <div className="lb-position-progress-card">
            <p className="lb-position-progress-title">
              {position.nextTarget.pointsToPass} points to pass {position.nextTarget.name} (#
              {position.nextTarget.rank})
            </p>
            <ProgressBar
              percent={position.nextTarget.progressPercent}
              label={`Points to pass ${position.nextTarget.name} (#${position.nextTarget.rank})`}
              valueText={`${position.nextTarget.pointsToPass} points to pass`}
              variant="accent"
            />
          </div>

          <p className="lb-position-quick-label">{position.quickWaysLabel}</p>
          <ul className="lb-position-quick-list">
            {position.quickWays.map((way) => (
              <li key={way.id}>
                {way.label} +{way.points}
              </li>
            ))}
          </ul>
        </section>

        <section className="lb-surface lb-week-panel" aria-labelledby="lb-week-title">
          <header className="lb-week-head">
            <h3 id="lb-week-title" className="lb-view-title">
              {pointsByWeek.title}
            </h3>
            <span className="lb-week-meta">{pointsByWeek.meta}</span>
          </header>

          <figure className="lb-week-figure">
            <figcaption className="lb-visually-hidden">
              {pointsByWeek.title} — {pointsByWeek.meta}
            </figcaption>
            <ol className="lb-week-chart" aria-label={pointsByWeek.title}>
              {pointsByWeek.weeks.map((week) => {
                const height = Math.max(4, Math.round((week.points / maxPoints) * 205));
                return (
                  <li
                    key={week.id}
                    className="lb-week-col"
                    aria-label={`${week.label}: ${week.points} points`}
                  >
                    <span
                      className={cn(
                        "lb-week-bar",
                        week.isCurrent && "lb-week-bar-current"
                      )}
                      style={{ height: `${height}px` }}
                      aria-hidden="true"
                    >
                      <span className="lb-week-value">{week.points}</span>
                    </span>
                    <span className="lb-week-label" aria-hidden="true">
                      {week.label}
                    </span>
                  </li>
                );
              })}
            </ol>
          </figure>
        </section>
      </aside>
    </div>
  );
}
