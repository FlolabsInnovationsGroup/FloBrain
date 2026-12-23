"use client";

import { MEETINGS_CALENDAR_MONTH, MOCK_MEETING_LIST, TEAM_COLORS } from "./homeMockData";
import { MEETING_TEAMS, type MeetingTeam } from "./homeTypes";

const MEETING_DOTS = MOCK_MEETING_LIST.reduce<Record<number, MeetingTeam[]>>((dots, meeting) => {
  const day = Number(meeting.startsAt.slice(8, 10));
  const month = Number(meeting.startsAt.slice(5, 7));
  if (month !== MEETINGS_CALENDAR_MONTH.month + 1) return dots;
  dots[day] = [...(dots[day] ?? []), meeting.team];
  return dots;
}, {});

const WEEKDAYS = ["S", "M", "T", "W", "T", "F", "S"];

function daysInMonth(year: number, month: number): number {
  return new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
}

function startWeekday(year: number, month: number): number {
  return new Date(Date.UTC(year, month, 1)).getUTCDay();
}

type MeetingsCalendarProps = {
  selectedTeams: readonly MeetingTeam[];
  onToggleTeam: (team: MeetingTeam) => void;
};

/** December 2026 month grid and team filters from the Meetings list frame. */
export function MeetingsCalendar({ selectedTeams, onToggleTeam }: MeetingsCalendarProps) {
  const { year, month, selectedDay } = MEETINGS_CALENDAR_MONTH;
  const blanks = startWeekday(year, month);
  const total = daysInMonth(year, month);
  const cells = [...Array(blanks).fill(null), ...Array.from({ length: total }, (_, i) => i + 1)];

  return (
    <div className="fb-meeting-home-calendar">
      <div className="fb-meeting-home-calendar-head">
        <button type="button" aria-label="Previous month">
          ‹
        </button>
        <p>December {year}</p>
        <button type="button" aria-label="Next month">
          ›
        </button>
      </div>
      <div className="fb-meeting-home-calendar-week" aria-hidden="true">
        {WEEKDAYS.map((day, index) => (
          <span key={`${day}-${index}`}>{day}</span>
        ))}
      </div>
      <div className="fb-meeting-home-calendar-grid" role="grid" aria-label="December 2026">
        {cells.map((day, index) =>
          day ? (
            <span
              key={day}
              className={`fb-meeting-home-calendar-day${
                day === selectedDay ? " fb-meeting-home-calendar-day--selected" : ""
              }`}
            >
              {day}
              {MEETING_DOTS[day]?.length ? (
                <span className="fb-meeting-home-calendar-dots" aria-hidden="true">
                  {MEETING_DOTS[day].slice(0, 3).map((team, index) => (
                    <span
                      key={`${team}-${index}`}
                      className="fb-meeting-home-calendar-dot"
                      style={{ background: TEAM_COLORS[team] }}
                    />
                  ))}
                </span>
              ) : null}
            </span>
          ) : (
            <span key={`blank-${index}`} />
          )
        )}
      </div>

      <ul className="fb-meeting-home-team-filters">
        {MEETING_TEAMS.map((team) => {
          const checked = selectedTeams.includes(team);
          return (
            <li key={team}>
              <label>
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => onToggleTeam(team)}
                />
                <span
                  className="fb-meeting-home-team-dot"
                  style={{ background: TEAM_COLORS[team] }}
                  aria-hidden="true"
                />
                {team}
              </label>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
