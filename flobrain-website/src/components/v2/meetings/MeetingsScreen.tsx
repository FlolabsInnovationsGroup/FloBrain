"use client";

import { useState } from "react";
import { MeetingChatPanel } from "./MeetingChatPanel";
import { MeetingControls } from "./MeetingControls";
import { MeetingParticipantStrip } from "./MeetingParticipantStrip";
import { MeetingSidebar } from "./MeetingSidebar";
import { MeetingStage } from "./MeetingStage";
import { WaitingStatusIcon } from "./MeetingIcons";
import { DEFAULT_MEETING_STATE, MOCK_MEETING_ROOM } from "./meetingMockData";
import type { MeetingChatChannel, MeetingRoomData, MeetingRoomState } from "./meetingTypes";
import "./meetings.css";

type MeetingsScreenProps = {
  room?: MeetingRoomData;
  initialState?: MeetingRoomState;
};

export function MeetingsScreen({
  room = MOCK_MEETING_ROOM,
  initialState = DEFAULT_MEETING_STATE,
}: MeetingsScreenProps) {
  const [meetingState, setMeetingState] = useState<MeetingRoomState>(initialState);
  const [channel, setChannel] = useState<MeetingChatChannel>("group");
  const [microphoneOn, setMicrophoneOn] = useState(true);
  const [cameraOn, setCameraOn] = useState(true);
  const isWaiting = meetingState === "waiting";

  return (
    <main className={`fb-meeting fb-meeting--${meetingState}`} data-state={meetingState}>
      <div className="fb-meeting-shell">
        {isWaiting ? (
          <header className="fb-meeting-waiting-header">
            <div className="fb-meeting-waiting-heading">
              <h1 className="fb-meeting-waiting-title-main">{room.title}</h1>
              <p className="fb-meeting-waiting-date">{room.headerDateLabel}</p>
            </div>
            <div className="fb-meeting-waiting-pill" role="status">
              <WaitingStatusIcon size={20} />
              <span>{room.waitingStatusLabel}</span>
            </div>
          </header>
        ) : null}

        <div className="fb-meeting-body">
          <MeetingSidebar
            state={meetingState}
            room={room}
            onEnterRooms={() => setMeetingState("active")}
          />

          <div className="fb-meeting-main">
            <MeetingParticipantStrip state={meetingState} room={room} />
            <MeetingStage state={meetingState} room={room} />
          </div>

          <MeetingChatPanel
            state={meetingState}
            room={room}
            channel={channel}
            onChannelChange={setChannel}
          />
        </div>

        <MeetingControls
          state={meetingState}
          microphoneOn={microphoneOn}
          cameraOn={cameraOn}
          onToggleMicrophone={() => setMicrophoneOn((value) => !value)}
          onToggleCamera={() => setCameraOn((value) => !value)}
          onLeave={() => setMeetingState("waiting")}
        />
      </div>

      <p className="fb-meeting-sr-only" role="status" aria-live="polite">
        {isWaiting ? "Meeting waiting to start" : "Meeting in progress"}
      </p>
    </main>
  );
}
