"use client";

import type { ReactNode } from "react";
import type { MeetingRoomState } from "./meetingTypes";
import {
  ChatBubbleIcon,
  MicIcon,
  MoreDotsIcon,
  MutedMicIcon,
  RecordControlIcon,
  ScreenShareIcon,
  VideoIcon,
} from "./MeetingIcons";

type MeetingControlsProps = {
  state: MeetingRoomState;
  microphoneOn: boolean;
  cameraOn: boolean;
  onToggleMicrophone: () => void;
  onToggleCamera: () => void;
  onLeave?: () => void;
  /** Replaces the Leave button on the right, e.g. Cancel + Join Meeting on the join screens. */
  actions?: ReactNode;
};

export function MeetingControls({
  state,
  microphoneOn,
  cameraOn,
  onToggleMicrophone,
  onToggleCamera,
  onLeave,
  actions,
}: MeetingControlsProps) {
  return (
    <footer className="fb-meeting-controls" data-state={state} aria-label="Meeting controls">
      <div className="fb-meeting-controls-left">
        <button
          type="button"
          className={`fb-meeting-round-btn fb-meeting-round-btn--accent${
            microphoneOn ? "" : " fb-meeting-round-btn--off"
          }`}
          aria-label={microphoneOn ? "Mute microphone" : "Unmute microphone"}
          aria-pressed={!microphoneOn}
          onClick={onToggleMicrophone}
        >
          {microphoneOn ? <MicIcon size={17} /> : <MutedMicIcon size={17} />}
        </button>
        <button
          type="button"
          className={`fb-meeting-round-btn fb-meeting-round-btn--accent${
            cameraOn ? "" : " fb-meeting-round-btn--off"
          }`}
          aria-label={cameraOn ? "Turn off camera" : "Turn on camera"}
          aria-pressed={!cameraOn}
          onClick={onToggleCamera}
        >
          <VideoIcon size={18} />
        </button>
      </div>

      <div className="fb-meeting-controls-center">
        <button
          type="button"
          className="fb-meeting-round-btn fb-meeting-round-btn--navy"
          aria-label="Share screen"
        >
          <ScreenShareIcon size={18} />
        </button>
        <button
          type="button"
          className="fb-meeting-round-btn fb-meeting-round-btn--record"
          aria-label="Record meeting"
        >
          <RecordControlIcon size={22} />
        </button>
        <button
          type="button"
          className="fb-meeting-round-btn fb-meeting-round-btn--navy"
          aria-label="Toggle chat"
        >
          <ChatBubbleIcon size={18} />
        </button>
        <button
          type="button"
          className="fb-meeting-round-btn fb-meeting-round-btn--navy"
          aria-label="More options"
        >
          <MoreDotsIcon size={18} />
        </button>
      </div>

      <div className="fb-meeting-controls-right">
        {actions ?? (
          <button type="button" className="fb-meeting-leave-btn" onClick={onLeave}>
            Leave
          </button>
        )}
      </div>
    </footer>
  );
}
