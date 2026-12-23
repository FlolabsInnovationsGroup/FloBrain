"use client";

import { Play } from "lucide-react";
import { useMemo, useState } from "react";

import { formatLongDate, formatTime } from "../lobby/lobbyFormat";
import { MOCK_MEETING_RECORDINGS, TEAM_COLORS } from "./homeMockData";
import {
  MEETING_TEAMS,
  type MeetingRecordingItem,
  type MeetingTeam,
  type RecordingDateFilter,
  type RecordingSort,
} from "./homeTypes";

const TODAY = "2026-12-04";

function inDateFilter(recording: MeetingRecordingItem, filter: RecordingDateFilter): boolean {
  const day = recording.recordedAt.slice(0, 10);
  if (filter === "today") return day === TODAY;
  if (filter === "week") return day >= "2026-11-30" && day <= TODAY;
  if (filter === "month" || filter === "custom") return day >= "2026-11-04";
  return true;
}

type RecordingsPanelProps = {
  selectedId: string;
  onSelect: (recording: MeetingRecordingItem) => void;
};

export function RecordingsPanel({ selectedId, onSelect }: RecordingsPanelProps) {
  const [query, setQuery] = useState("");
  const [dateFilter, setDateFilter] = useState<RecordingDateFilter>("month");
  const [team, setTeam] = useState<MeetingTeam | "all">("all");
  const [sort, setSort] = useState<RecordingSort>("newest");

  const recordings = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return MOCK_MEETING_RECORDINGS.filter((recording) => {
      const matchesQuery =
        !needle ||
        recording.title.toLowerCase().includes(needle) ||
        recording.team.toLowerCase().includes(needle) ||
        recording.host.toLowerCase().includes(needle);
      const matchesTeam = team === "all" || recording.team === team;
      return matchesQuery && matchesTeam && inDateFilter(recording, dateFilter);
    }).sort((a, b) =>
      sort === "newest"
        ? b.recordedAt.localeCompare(a.recordedAt)
        : a.recordedAt.localeCompare(b.recordedAt)
    );
  }, [query, dateFilter, team, sort]);

  const selected =
    recordings.find((recording) => recording.id === selectedId) ??
    recordings[0] ??
    MOCK_MEETING_RECORDINGS[0];
  const filtersActive =
    query.trim() !== "" || dateFilter !== "month" || team !== "all" || sort !== "newest";

  function clearFilters() {
    setQuery("");
    setDateFilter("month");
    setTeam("all");
    setSort("newest");
  }

  return (
    <div className="fb-meeting-home-main fb-meeting-home-main--recordings">
      <div className="fb-meeting-home-toolbar fb-meeting-home-toolbar--recordings">
        <label className="fb-meeting-home-search">
          <span className="fb-meeting-sr-only">Search recordings</span>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search recordings, people or topics..."
          />
        </label>
        <div className="fb-meeting-home-filters" role="group" aria-label="Filter recordings by date">
          {(
            [
              ["today", "Today"],
              ["week", "This week"],
              ["month", "Last 30 days"],
              ["custom", "Custom"],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              type="button"
              className={`fb-meeting-home-chip${dateFilter === value ? " fb-meeting-home-chip--on" : ""}`}
              aria-pressed={dateFilter === value}
              onClick={() => setDateFilter(value)}
            >
              {label}
            </button>
          ))}
        </div>
        <label className="fb-meeting-home-select">
          <span className="fb-meeting-sr-only">Filter by team</span>
          <select
            value={team}
            onChange={(event) => setTeam(event.target.value as MeetingTeam | "all")}
          >
            <option value="all">All teams</option>
            {MEETING_TEAMS.map((teamName) => (
              <option key={teamName} value={teamName}>
                {teamName}
              </option>
            ))}
          </select>
        </label>
        <label className="fb-meeting-home-select">
          <span className="fb-meeting-sr-only">Sort recordings</span>
          <select value={sort} onChange={(event) => setSort(event.target.value as RecordingSort)}>
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
          </select>
        </label>
        <button
          type="button"
          className="fb-meeting-home-clear"
          onClick={clearFilters}
          disabled={!filtersActive}
        >
          Clear filters
        </button>
      </div>

      <div className="fb-meeting-home-table-wrap">
        <table className="fb-meeting-home-table">
          <thead>
            <tr>
              <th>Recording</th>
              <th>Team</th>
              <th>Date</th>
              <th>Duration</th>
              <th>People</th>
              <th>
                <span className="fb-meeting-sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {recordings.length === 0 ? (
              <tr>
                <td colSpan={6} className="fb-meeting-home-empty">
                  No recordings match these filters.
                </td>
              </tr>
            ) : null}
            {recordings.map((recording) => (
              <tr
                key={recording.id}
                className={recording.id === selected.id ? "fb-meeting-home-table-row--selected" : ""}
              >
                <td>
                  <button
                    type="button"
                    className="fb-meeting-home-recording-cell"
                    onClick={() => onSelect(recording)}
                  >
                    <span className="fb-meeting-home-play" aria-hidden="true">
                      <Play size={10} fill="currentColor" />
                    </span>
                    <span>
                      <span className="fb-meeting-home-title">{recording.title}</span>
                      <span className="fb-meeting-home-host">{recording.host}</span>
                    </span>
                    <span className="fb-meeting-home-duration-badge">{recording.durationLabel}</span>
                  </button>
                </td>
                <td>
                  <span className="fb-meeting-home-tag" style={{ color: TEAM_COLORS[recording.team] }}>
                    {recording.team}
                  </span>
                </td>
                <td>{recording.dateLabel}</td>
                <td>{recording.durationLabel}</td>
                <td>
                  <span className="fb-meeting-home-avatars" aria-label={`${recording.peopleCount} people`}>
                    {["KA", "DT", "SZ"].map((initials) => (
                      <span key={initials} className="fb-meeting-home-avatar">
                        {initials}
                      </span>
                    ))}
                    {recording.peopleCount > 3 ? (
                      <span className="fb-meeting-home-more">+{recording.peopleCount - 3}</span>
                    ) : null}
                  </span>
                </td>
                <td>
                  <button
                    type="button"
                    className="fb-meeting-home-more-btn"
                    aria-label={`More actions for ${recording.title}`}
                    onClick={() => onSelect(recording)}
                  >
                    ···
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <aside className="fb-meeting-home-aside fb-meeting-home-recording-detail" aria-label="Selected recording">
        <p className="fb-meeting-home-selected-kicker">Selected recording</p>
        <div className="fb-meeting-home-recording-preview">
          <button type="button" className="fb-meeting-home-preview-play" aria-label={`Play ${selected.title}`}>
            <Play size={18} fill="currentColor" />
          </button>
          <span className="fb-meeting-home-preview-duration">{selected.durationLabel}</span>
        </div>
        <h2>{selected.title}</h2>
        <p className="fb-meeting-home-tag" style={{ color: TEAM_COLORS[selected.team] }}>
          {selected.team}
        </p>
        <p className="fb-meeting-home-detail-meta">
          {formatLongDate(selected.recordedAt)} · {formatTime(selected.recordedAt)}
        </p>
        <p className="fb-meeting-home-detail-meta">{selected.host}</p>
        <p className="fb-meeting-home-detail-meta">
          Attendees · {selected.peopleCount} people
        </p>
        <p className="fb-meeting-home-summary-label">Summary</p>
        <p className="fb-meeting-home-summary">{selected.summary}</p>
        <div className="fb-meeting-home-detail-actions">
          <button type="button">Transcript</button>
          <button type="button">Share</button>
        </div>
      </aside>
    </div>
  );
}
