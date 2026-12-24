"use client";

import Link from "next/link";
import { ChevronLeft, Play } from "lucide-react";

import { MeetingUpcomingList } from "../MeetingUpcomingList";
import { formatShortDate } from "./lobbyFormat";
import { useMeetingLobby } from "./MeetingLobbyProvider";

/** Join-screen sidebar: upcoming meetings, recent recordings, and a way back. */
export function LobbySidebar() {
  const { lobby } = useMeetingLobby();

  return (
    <aside className="fb-meeting-sidebar fb-meeting-lobby-sidebar" aria-label="Meetings sidebar">
      <div className="fb-meeting-sidebar-panel">
        <h2 className="fb-meeting-sidebar-heading">Upcoming Meetings</h2>
        <MeetingUpcomingList meetings={lobby.upcomingMeetings} showIcons />
        <Link href="/meetings" className="fb-meeting-view-all">
          View all {lobby.upcomingCount} events
        </Link>

        <h2 className="fb-meeting-recordings">Meeting Recordings</h2>
        <div className="fb-meeting-sidebar-divider" aria-hidden="true" />
        <ul className="fb-meeting-lobby-recordings">
          {lobby.recordings.map((recording) => (
            <li key={recording.id} className="fb-meeting-lobby-recording">
              <Link
                href="/meetings/recordings"
                className="fb-meeting-lobby-recording-play"
                aria-label={`Play ${recording.title} recording`}
              >
                <Play size={8} fill="currentColor" aria-hidden="true" />
              </Link>
              <span className="fb-meeting-lobby-recording-text">
                <span className="fb-meeting-lobby-recording-title">{recording.title}</span>
                <span className="fb-meeting-lobby-recording-meta">
                  <time dateTime={recording.recordedOn}>{formatShortDate(recording.recordedOn)}</time>
                  {" · "}
                  {recording.durationLabel}
                </span>
              </span>
            </li>
          ))}
        </ul>
        <Link href="/meetings/recordings" className="fb-meeting-view-all">
          View all recordings
        </Link>

        <Link href="/meetings" className="fb-meeting-lobby-back">
          <ChevronLeft size={12} aria-hidden="true" />
          Back to meetings
        </Link>
      </div>
    </aside>
  );
}
