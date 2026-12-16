"use client";

import type { MeetingRoomData, MeetingRoomState } from "./meetingTypes";
import { CalendarIcon, LinkIcon, PlusIcon } from "./MeetingIcons";

type MeetingSidebarProps = {
  state: MeetingRoomState;
  room: MeetingRoomData;
  onEnterRooms: () => void;
};

async function copyToClipboard(value: string) {
  if (typeof navigator === "undefined" || !navigator.clipboard) return;
  try {
    await navigator.clipboard.writeText(value);
  } catch {
    // Clipboard permissions are optional for this UI-only screen.
  }
}

export function MeetingSidebar({ state, room, onEnterRooms }: MeetingSidebarProps) {
  const isWaiting = state === "waiting";

  return (
    <aside className="fb-meeting-sidebar" aria-label="Meetings sidebar">
      {!isWaiting ? (
        <div className="fb-meeting-sidebar-header">
          <h1 className="fb-meeting-sidebar-title">{room.sidebarTitle}</h1>
          <p className="fb-meeting-sidebar-date">{room.sidebarDateLabel}</p>
        </div>
      ) : null}

      <div className="fb-meeting-sidebar-panel">
        <p className="fb-meeting-sidebar-heading">Upcoming Meetings</p>

        <div className="fb-meeting-upcoming-list">
          {room.upcomingMeetings.map((meeting) => (
            <article
              key={meeting.id}
              className={`fb-meeting-upcoming-card${
                meeting.highlighted ? " fb-meeting-upcoming-card--highlighted" : ""
              }`}
            >
              <p className="fb-meeting-upcoming-time">
                {isWaiting ? <CalendarIcon size={9} className="fb-meeting-upcoming-icon" /> : null}
                <span>{meeting.timeLabel}</span>
              </p>
              <p className="fb-meeting-upcoming-title">{meeting.title}</p>
              <div className="fb-meeting-upcoming-meta">
                <span className="fb-meeting-upcoming-tag">{meeting.tag}</span>
                <span className="fb-meeting-upcoming-recurrence">{meeting.recurrence}</span>
              </div>
              <div className="fb-meeting-upcoming-link-row">
                {isWaiting ? <LinkIcon size={9} className="fb-meeting-upcoming-icon" /> : null}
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

        <button type="button" className="fb-meeting-view-all">
          View all {room.upcomingCount} events
        </button>

        <p className="fb-meeting-recordings">Meeting Recordings</p>
        {isWaiting ? <div className="fb-meeting-sidebar-divider" aria-hidden="true" /> : null}

        <div className="fb-meeting-sidebar-actions">
          <button
            type="button"
            className="fb-meeting-sidebar-btn fb-meeting-sidebar-btn--primary"
            onClick={onEnterRooms}
          >
            Enter Rooms
          </button>
          <button type="button" className="fb-meeting-sidebar-btn fb-meeting-sidebar-btn--light">
            {isWaiting ? <PlusIcon size={11} className="fb-meeting-sidebar-btn-icon" /> : null}
            <span>Create New Meeting</span>
          </button>
          <button type="button" className="fb-meeting-sidebar-btn fb-meeting-sidebar-btn--upload">
            Upload Meeting
          </button>
        </div>
      </div>
    </aside>
  );
}
