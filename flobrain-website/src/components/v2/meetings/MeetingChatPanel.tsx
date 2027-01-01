"use client";

import { useState, type ReactNode } from "react";
import type { MeetingChatChannel, MeetingRoomState } from "./meetingTypes";
import { ChevronUpIcon, SpeechBubbleDotsIcon } from "./MeetingIcons";

const CHANNELS: readonly { id: MeetingChatChannel; label: string }[] = [
  { id: "group", label: "Group" },
  { id: "personal", label: "Personal" },
];

type MeetingChatPanelProps = {
  state: MeetingRoomState;
  /** Shown above the chat during a call. */
  timer: ReactNode;
};

/**
 * Chat column. Holds its place in the layout: messages come with the separate
 * saved-chat task (/api/meetings/<id>/chat/), so sending is disabled for now.
 */
export function MeetingChatPanel({ state, timer }: MeetingChatPanelProps) {
  const [channel, setChannel] = useState<MeetingChatChannel>("group");

  return (
    <aside className="fb-meeting-chat-column" aria-label="Meeting chat">
      {state === "active" ? <div className="fb-meeting-chat-topbar">{timer}</div> : null}
      <div className="fb-meeting-chat-frame">
        <div className="fb-meeting-chat-panel">
          <span className="fb-meeting-chat-collapse" aria-hidden="true">
            <ChevronUpIcon size={14} />
          </span>

          <div className="fb-meeting-chat-toggle" role="group" aria-label="Chat channel">
            {CHANNELS.map(({ id, label }) => (
              <button
                key={id}
                type="button"
                className={`fb-meeting-chat-toggle-btn${
                  channel === id ? " fb-meeting-chat-toggle-btn--selected" : ""
                }`}
                aria-pressed={channel === id}
                onClick={() => setChannel(id)}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="fb-meeting-chat-empty">
            <span className="fb-meeting-chat-empty-icon" aria-hidden="true">
              <SpeechBubbleDotsIcon size={27} />
            </span>
            <p className="fb-meeting-chat-empty-title">No messages yet</p>
            <p className="fb-meeting-chat-empty-text">Chat isn&apos;t available yet.</p>
          </div>

          <form className="fb-meeting-chat-composer" onSubmit={(event) => event.preventDefault()}>
            <input
              type="text"
              className="fb-meeting-chat-input"
              placeholder="Type Something..."
              aria-label="Type a message"
              disabled
            />
          </form>
        </div>
      </div>
    </aside>
  );
}
