"use client";

import Link from "next/link";
import type { MeetingRoomData, MeetingRoomState } from "./meetingTypes";
import { PlusIcon } from "./MeetingIcons";
import { MeetingUpcomingList } from "./MeetingUpcomingList";

type MeetingSidebarProps = {
  state: MeetingRoomState;
  room: MeetingRoomData;
  onEnterRooms: () => void;
};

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

        <MeetingUpcomingList meetings={room.upcomingMeetings} showIcons={isWaiting} />

        <Link href="/meetings" className="fb-meeting-view-all">
          View all {room.upcomingCount} events
        </Link>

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
