"use client";

import { CalendarIcon, LinkIcon } from "./MeetingIcons";
import type { MeetingUpcoming } from "./meetingTypes";

async function copyToClipboard(value: string) {
  if (typeof navigator === "undefined" || !navigator.clipboard) return;
  try {
    await navigator.clipboard.writeText(value);
  } catch {
    // Clipboard permissions are optional for this UI-only screen.
  }
}

type MeetingUpcomingListProps = {
  meetings: readonly MeetingUpcoming[];
  /** Calendar and link icons beside the time and link (waiting room and join screens). */
  showIcons?: boolean;
};

/** Upcoming meeting cards with a Copy-link button. Shared by the meeting room and join screens. */
export function MeetingUpcomingList({ meetings, showIcons = false }: MeetingUpcomingListProps) {
  return (
    <div className="fb-meeting-upcoming-list">
      {meetings.map((meeting) => (
        <article
          key={meeting.id}
          className={`fb-meeting-upcoming-card${
            meeting.highlighted ? " fb-meeting-upcoming-card--highlighted" : ""
          }`}
        >
          <p className="fb-meeting-upcoming-time">
            {showIcons ? <CalendarIcon size={9} className="fb-meeting-upcoming-icon" /> : null}
            <span>{meeting.timeLabel}</span>
          </p>
          <p className="fb-meeting-upcoming-title">{meeting.title}</p>
          <div className="fb-meeting-upcoming-meta">
            <span className="fb-meeting-upcoming-tag">{meeting.tag}</span>
            <span className="fb-meeting-upcoming-recurrence">{meeting.recurrence}</span>
          </div>
          <div className="fb-meeting-upcoming-link-row">
            {showIcons ? <LinkIcon size={9} className="fb-meeting-upcoming-icon" /> : null}
            <span className="fb-meeting-upcoming-link" title={meeting.linkLabel}>
              {meeting.linkLabel}
            </span>
            <button
              type="button"
              className="fb-meeting-copy"
              aria-label={`Copy link for ${meeting.title}`}
              onClick={() => void copyToClipboard(meeting.linkUrl)}
            >
              Copy
            </button>
          </div>
        </article>
      ))}
    </div>
  );
}
