"use client";

import { Hourglass } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";

import { useWaitingRoom } from "@/hooks/useWaitingRoom";
import { MEETINGS_HOME } from "../meetingPaths";
import { useMeetingLobby } from "./MeetingLobbyProvider";
import { RoomStatusCard } from "./RoomStatusCard";

/** Meeting Still in Progress: you wait here until the previous meeting ends. */
export function WaitingRoom() {
  const { lobby, joinPath, enterRoom } = useMeetingLobby();
  const router = useRouter();
  const { meeting } = lobby;
  const occurrenceStart = meeting.startsAt;
  const { waitingRoom, leave } = useWaitingRoom({
    meetingId: meeting.id,
    occurrenceStart,
    initial: lobby.waitingRoom,
    enabled: true,
  });
  const current = waitingRoom.currentMeeting;
  const previousCurrent = useRef(current);

  useEffect(() => {
    const previous = previousCurrent.current;
    previousCurrent.current = current;
    // The earlier meeting ended while this tab was open: go straight in.
    if (previous && !current) enterRoom();
  }, [current, enterRoom]);

  function handleLeave() {
    void leave().then(() => router.push(MEETINGS_HOME));
  }

  return (
    <section className="fb-meeting-lobby-waiting" aria-labelledby="meeting-waiting-title">
      <div className="fb-meeting-lobby-waiting-card">
        <span className="fb-meeting-lobby-hourglass" aria-hidden="true">
          <Hourglass size={22} strokeWidth={2.2} />
        </span>

        <h2 id="meeting-waiting-title" className="fb-meeting-lobby-waiting-title">
          {current ? "The previous meeting is still in progress" : "The room is ready"}
        </h2>
        <p className="fb-meeting-lobby-waiting-text" role="status">
          {current
            ? `You're in the waiting room. The host, ${meeting.host.name}, will let you in as soon as ${current.title} wraps up.`
            : `You're in the waiting room. The host, ${meeting.host.name}, will let you in shortly.`}
        </p>

        <RoomStatusCard meeting={meeting} waitingRoom={waitingRoom} />

        <div className="fb-meeting-lobby-waiting-actions">
          <Link
            href={joinPath}
            className="fb-meeting-lobby-btn fb-meeting-lobby-btn--dark"
          >
            Test mic &amp; camera
          </Link>
          <button
            type="button"
            className="fb-meeting-lobby-btn fb-meeting-lobby-btn--outline"
            onClick={handleLeave}
          >
            Leave waiting room
          </button>
        </div>

        <p className="fb-meeting-lobby-waiting-hint">
          You&apos;ll hear a sound when you&apos;re admitted.
        </p>
        <p className="fb-meeting-lobby-waiting-foot">
          You can keep this tab open. We&apos;ll let you in automatically when the room is free.
        </p>
      </div>
    </section>
  );
}
