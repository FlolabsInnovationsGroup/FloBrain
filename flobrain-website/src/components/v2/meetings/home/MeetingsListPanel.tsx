"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { LinkIcon } from "../MeetingIcons";
import { formatTime } from "../lobby/lobbyFormat";
import { MeetingsCalendar } from "./MeetingsCalendar";
import { MOCK_MEETING_LIST, TEAM_COLORS, meetingJoinPath } from "./homeMockData";
import { MEETING_TEAMS, type MeetingListItem, type MeetingTeam } from "./homeTypes";

function AvatarStack({ extraCount }: { extraCount: number }) {
  return (
    <span className="fb-meeting-home-avatars">
      {["KA", "DT", "SZ", "CG"].map((initials) => (
        <span key={initials} className="fb-meeting-home-avatar">
          {initials}
        </span>
      ))}
      <span className="fb-meeting-home-more">{extraCount} more</span>
    </span>
  );
}

type MeetingsListPanelProps = {
  selectedId: string;
  onSelect: (meeting: MeetingListItem) => void;
};

export function MeetingsListPanel({ selectedId, onSelect }: MeetingsListPanelProps) {
  const [team, setTeam] = useState<MeetingTeam | "all">("all");
  const [view, setView] = useState<"list" | "more">("list");
  const [calendarTeams, setCalendarTeams] = useState<MeetingTeam[]>([...MEETING_TEAMS]);
  const [reminded, setReminded] = useState<Record<string, boolean>>({});

  const meetings = useMemo(
    () =>
      MOCK_MEETING_LIST.filter((meeting) => {
        const teamOk = team === "all" || meeting.team === team;
        const calendarOk = calendarTeams.includes(meeting.team);
        return teamOk && calendarOk;
      }),
    [team, calendarTeams]
  );

  const selected =
    meetings.find((meeting) => meeting.id === selectedId) ?? meetings[0] ?? MOCK_MEETING_LIST[0];

  useEffect(() => {
    if (meetings[0] && !meetings.some((meeting) => meeting.id === selectedId)) {
      onSelect(meetings[0]);
    }
  }, [meetings, onSelect, selectedId]);

  function toggleCalendarTeam(next: MeetingTeam) {
    setCalendarTeams((current) =>
      current.includes(next) ? current.filter((teamName) => teamName !== next) : [...current, next]
    );
  }

  return (
    <div className="fb-meeting-home-main">
      <div className="fb-meeting-home-toolbar">
        <div className="fb-meeting-home-filters" role="group" aria-label="Filter meetings by team">
          <button
            type="button"
            className={`fb-meeting-home-chip${team === "all" ? " fb-meeting-home-chip--on" : ""}`}
            aria-pressed={team === "all"}
            onClick={() => setTeam("all")}
          >
            All teams
          </button>
          {MEETING_TEAMS.map((teamName) => (
            <button
              key={teamName}
              type="button"
              className={`fb-meeting-home-chip${team === teamName ? " fb-meeting-home-chip--on" : ""}`}
              aria-pressed={team === teamName}
              onClick={() => setTeam(teamName)}
            >
              {teamName}
            </button>
          ))}
        </div>
        <div className="fb-meeting-home-view" role="group" aria-label="Meetings view">
          <button
            type="button"
            className={view === "list" ? "fb-meeting-home-view-btn--on" : ""}
            aria-pressed={view === "list"}
            onClick={() => setView("list")}
          >
            List
          </button>
          <button
            type="button"
            className={view === "more" ? "fb-meeting-home-view-btn--on" : ""}
            aria-pressed={view === "more"}
            onClick={() => setView("more")}
          >
            More
          </button>
        </div>
      </div>

      <div className={`fb-meeting-home-list${view === "more" ? " fb-meeting-home-list--more" : ""}`}>
        {meetings.length === 0 ? (
          <p className="fb-meeting-home-empty">No meetings match these filters.</p>
        ) : null}
        {meetings.map((meeting) => {
          const isSelected = meeting.id === selected.id;
          return (
            <article
              key={meeting.id}
              className={`fb-meeting-home-row${isSelected ? " fb-meeting-home-row--selected" : ""}`}
            >
              <button
                type="button"
                className="fb-meeting-home-row-main"
                onClick={() => onSelect(meeting)}
              >
                <span className="fb-meeting-home-time">{meeting.timeLabel}</span>
                <span className="fb-meeting-home-copy">
                  <span className="fb-meeting-home-title">{meeting.title}</span>
                  <span className="fb-meeting-home-meta">
                    <span
                      className="fb-meeting-home-tag"
                      style={{ color: TEAM_COLORS[meeting.team] }}
                    >
                      {meeting.team}
                    </span>
                    <span>{meeting.recurrence}</span>
                    <span className="fb-meeting-home-link">
                      <LinkIcon size={9} />
                      {meeting.linkLabel}
                    </span>
                  </span>
                  {view === "more" ? (
                    <span className="fb-meeting-home-window">
                      {formatTime(meeting.startsAt)} – {formatTime(meeting.endsAt)}
                    </span>
                  ) : null}
                </span>
                <AvatarStack extraCount={meeting.extraCount} />
              </button>
              {meeting.action === "join" ? (
                <Link href={meetingJoinPath(meeting.id)} className="fb-meeting-home-join-now">
                  Join Now
                </Link>
              ) : (
                <button
                  type="button"
                  className="fb-meeting-home-remind"
                  aria-pressed={Boolean(reminded[meeting.id])}
                  onClick={() =>
                    setReminded((current) => ({ ...current, [meeting.id]: !current[meeting.id] }))
                  }
                >
                  {reminded[meeting.id] ? "Reminder set" : "Remind Me"}
                </button>
              )}
            </article>
          );
        })}
      </div>

      <aside className="fb-meeting-home-aside" aria-label="Meeting calendar">
        <MeetingsCalendar selectedTeams={calendarTeams} onToggleTeam={toggleCalendarTeam} />
        <div className="fb-meeting-home-selected">
          <p className="fb-meeting-home-selected-kicker">{selected.timeLabel}</p>
          <h2>{selected.title}</h2>
          <p className="fb-meeting-home-selected-meta">
            <span style={{ color: TEAM_COLORS[selected.team] }}>{selected.team}</span>
            <span>{selected.recurrence}</span>
          </p>
          <p className="fb-meeting-home-selected-link">
            <LinkIcon size={10} />
            {selected.linkLabel}
          </p>
          <Link href={meetingJoinPath(selected.id)} className="fb-meeting-home-join">
            Join
          </Link>
        </div>
      </aside>
    </div>
  );
}
