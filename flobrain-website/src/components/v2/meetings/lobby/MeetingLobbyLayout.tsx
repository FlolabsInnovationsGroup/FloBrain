"use client";

import { usePathname, useRouter } from "next/navigation";
import type { ReactNode } from "react";

import { CallNotices } from "../CallNotice";
import { MeetingControls } from "../MeetingControls";
import { MEETINGS_HOME } from "../meetingPaths";
import { formatLongDate, formatTime } from "./lobbyFormat";
import { LobbySidebar } from "./LobbySidebar";
import { useMeetingLobby } from "./MeetingLobbyProvider";

// Shared meeting classes and --fb-meeting-* colours; join-screen styles are in globals.css.
import "../meetings.css";

/**
 * Shared frame for the join screens: heading, meeting title and time, the sidebar,
 * the preview area (`children`) and the bottom bar with Cancel / Join Meeting.
 */
export function MeetingLobbyLayout({ children }: { children: ReactNode }) {
  const { lobby, preferences, updatePreferences, waitingPath, enterRoom, isEntering, enterError } =
    useMeetingLobby();
  const router = useRouter();
  const pathname = usePathname();
  const { meeting, waitingRoom } = lobby;
  const inWaitingRoom = pathname.endsWith("/waiting");

  function handleJoin() {
    // While the previous meeting runs you wait for it; the waiting room can skip ahead.
    if (!inWaitingRoom && waitingRoom.currentMeeting) {
      router.push(waitingPath);
      return;
    }
    enterRoom();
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
          <div className="fb-meeting-lobby-stage relative">
            {children}
            <CallNotices
              notices={
                enterError ? [{ id: "join", tone: "error", message: enterError }] : []
              }
            />
          </div>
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
                disabled={isEntering}
                onClick={handleJoin}
              >
                {isEntering ? "Joining…" : "Join Meeting"}
              </button>
            </div>
          }
        />
      </div>
    </main>
  );
}
