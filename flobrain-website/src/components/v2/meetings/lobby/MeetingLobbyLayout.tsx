"use client";

import { usePathname, useRouter } from "next/navigation";
import type { ReactNode } from "react";

import { MeetingControls } from "../MeetingControls";
import { formatLongDate, formatTime } from "./lobbyFormat";
import { LobbySidebar } from "./LobbySidebar";
import { useMeetingLobby } from "./MeetingLobbyProvider";

// Shared meeting classes and --fb-meeting-* colours; join-screen styles are in globals.css.
import "../meetings.css";

/** Where Cancel, Back to meetings, Leave and (mock) admission go. */
export const MEETINGS_HOME = "/meetings";

/**
 * Shared frame for the join screens: heading, meeting title and time, the sidebar,
 * the preview area (`children`) and the bottom bar with Cancel / Join Meeting.
 */
export function MeetingLobbyLayout({ children }: { children: ReactNode }) {
  const { lobby, preferences, updatePreferences, basePath } = useMeetingLobby();
  const router = useRouter();
  const pathname = usePathname();
  const { meeting, waitingRoom } = lobby;
  const inWaitingRoom = pathname === `${basePath}/waiting`;

  function handleJoin() {
    // UI only: while the previous meeting runs you wait; otherwise (or once in the
    // waiting room) the mock lets you straight into the meeting room.
    if (!inWaitingRoom && waitingRoom.currentMeeting) {
      router.push(`${basePath}/waiting`);
      return;
    }
    router.push(MEETINGS_HOME);
  }

  return (
    <main
      className="fb-meeting fb-meeting--waiting fb-meeting--lobby"
      aria-labelledby="meeting-lobby-heading"
    >
      <div className="fb-meeting-lobby-shell">
        <header className="fb-meeting-lobby-header">
          <h1 id="meeting-lobby-heading" className="fb-meeting-lobby-heading">
            Check your camera and mic
          </h1>
          <div className="fb-meeting-lobby-meeting">
            <p className="fb-meeting-lobby-meeting-title">{meeting.title}</p>
            <p className="fb-meeting-lobby-meeting-date">
              <time dateTime={meeting.startsAt}>
                {formatLongDate(meeting.startsAt)} | {formatTime(meeting.startsAt)}
              </time>
            </p>
          </div>
        </header>

        <div className="fb-meeting-lobby-body">
          <LobbySidebar />
          <div className="fb-meeting-lobby-stage">{children}</div>
        </div>

        <MeetingControls
          state="waiting"
          microphoneOn={!preferences.muteMicrophoneOnJoin}
          cameraOn={!preferences.turnOffVideoOnJoin}
          onToggleMicrophone={() =>
            updatePreferences({ muteMicrophoneOnJoin: !preferences.muteMicrophoneOnJoin })
          }
          onToggleCamera={() =>
            updatePreferences({ turnOffVideoOnJoin: !preferences.turnOffVideoOnJoin })
          }
          actions={
            <div className="fb-meeting-lobby-actions">
              <button
                type="button"
                className="fb-meeting-lobby-btn fb-meeting-lobby-btn--light"
                onClick={() => router.push(MEETINGS_HOME)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="fb-meeting-lobby-btn fb-meeting-lobby-btn--primary"
                onClick={handleJoin}
              >
                Join Meeting
              </button>
            </div>
          }
        />
      </div>
    </main>
  );
}
