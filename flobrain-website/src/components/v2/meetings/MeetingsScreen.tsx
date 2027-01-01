"use client";

import type { ReactNode } from "react";
import { CallNotices, type CallNoticeItem } from "./CallNotice";
import { MeetingChatPanel } from "./MeetingChatPanel";
import { WaitingStatusIcon } from "./MeetingIcons";
import { MeetingParticipantStrip, type ParticipantTile } from "./MeetingParticipantStrip";
import { MeetingSidebar } from "./MeetingSidebar";
import { MeetingStage, type StageTile } from "./MeetingStage";
import type { MeetingRoomInfo } from "./meetingTypes";
import "./meetings.css";

type MeetingsScreenProps = {
  room: MeetingRoomInfo;
  /** Large tile. Null puts the whole screen in its waiting state. */
  stage: StageTile | null;
  tiles: readonly ParticipantTile[];
  waitingCount: number;
  waitingStatusLabel: string;
  notices: readonly CallNoticeItem[];
  controls: ReactNode;
  timer?: ReactNode;
  /** In-call device settings, shown over the stage. */
  settings?: ReactNode;
  /** Left out during a call, when there is nothing to enter. */
  onEnterRoom?: () => void;
};

/** The meeting room layout, before and during a call. Knows nothing about LiveKit. */
export function MeetingsScreen({
  room,
  stage,
  tiles,
  waitingCount,
  waitingStatusLabel,
  notices,
  controls,
  timer = null,
  settings = null,
  onEnterRoom,
}: MeetingsScreenProps) {
  const state = stage ? "active" : "waiting";

  return (
    <main className={`fb-meeting fb-meeting--${state}`} data-state={state}>
      <div className="fb-meeting-shell">
        {stage ? null : (
          <header className="fb-meeting-waiting-header">
            <div className="fb-meeting-waiting-heading">
              <h1 className="fb-meeting-waiting-title-main">{room.title}</h1>
              <p className="fb-meeting-waiting-date">{room.dateLabel}</p>
            </div>
            <div className="fb-meeting-waiting-pill" role="status">
              <WaitingStatusIcon size={20} />
              <span>{waitingStatusLabel}</span>
            </div>
          </header>
        )}

        <div className="fb-meeting-body">
          <MeetingSidebar state={state} room={room} onEnterRooms={onEnterRoom} />

          <div className="fb-meeting-main relative">
            <MeetingParticipantStrip tiles={tiles} waitingCount={waitingCount} />
            <MeetingStage tile={stage} scheduledTimeLabel={room.scheduledTimeLabel} />
            {settings}
            <CallNotices notices={notices} />
          </div>

          <MeetingChatPanel state={state} timer={timer} />
        </div>

        {controls}
      </div>

      <p className="fb-meeting-sr-only" role="status" aria-live="polite">
        {stage ? "Meeting in progress" : "Meeting waiting to start"}
      </p>
    </main>
  );
}
