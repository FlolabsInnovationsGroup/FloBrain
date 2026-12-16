"use client";

import { useState, type FormEvent } from "react";
import type {
  MeetingChatChannel,
  MeetingChatGroup,
  MeetingRoomData,
  MeetingRoomState,
} from "./meetingTypes";
import { ChevronUpIcon, RecordStatusIcon, SpeechBubbleDotsIcon } from "./MeetingIcons";

type MeetingChatPanelProps = {
  state: MeetingRoomState;
  room: MeetingRoomData;
  channel: MeetingChatChannel;
  onChannelChange: (channel: MeetingChatChannel) => void;
};

export function MeetingChatPanel({ state, room, channel, onChannelChange }: MeetingChatPanelProps) {
  const isWaiting = state === "waiting";
  const [draft, setDraft] = useState("");
  const [sentGroups, setSentGroups] = useState<MeetingChatGroup[]>([]);
  const chatGroups = [...room.chatGroups, ...sentGroups];

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isWaiting) return;
    const text = draft.trim();
    if (!text) return;

    setSentGroups((previous) => [
      ...previous,
      {
        id: `local-group-${previous.length}`,
        timestampLabel: "Now",
        messages: [
          {
            id: `local-message-${previous.length}`,
            sender: "You",
            text,
          },
        ],
      },
    ]);
    setDraft("");
  }

  return (
    <aside className="fb-meeting-chat-column" aria-label="Meeting chat">
      {!isWaiting ? (
        <div className="fb-meeting-chat-topbar">
          <div className="fb-meeting-timer" aria-label={`Elapsed time ${room.elapsedLabel}`}>
            <RecordStatusIcon size={20} />
            <span>{room.elapsedLabel}</span>
          </div>
        </div>
      ) : null}
      <div className="fb-meeting-chat-frame">
        <div className="fb-meeting-chat-panel">
          <span className="fb-meeting-chat-collapse" aria-hidden="true">
            <ChevronUpIcon size={14} />
          </span>

          <div className="fb-meeting-chat-toggle" role="group" aria-label="Chat channel">
            <button
              type="button"
              className={`fb-meeting-chat-toggle-btn${
                channel === "group" ? " fb-meeting-chat-toggle-btn--selected" : ""
              }`}
              aria-pressed={channel === "group"}
              onClick={() => onChannelChange("group")}
            >
              Group
            </button>
            <button
              type="button"
              className={`fb-meeting-chat-toggle-btn${
                channel === "personal" ? " fb-meeting-chat-toggle-btn--selected" : ""
              }`}
              aria-pressed={channel === "personal"}
              onClick={() => onChannelChange("personal")}
            >
              Personal
            </button>
          </div>

          {isWaiting ? (
            <div className="fb-meeting-chat-empty">
              <span className="fb-meeting-chat-empty-icon" aria-hidden="true">
                <SpeechBubbleDotsIcon size={27} />
              </span>
              <p className="fb-meeting-chat-empty-title">No messages yet</p>
              <p className="fb-meeting-chat-empty-text">
                {"Messages will appear here\nonce participants join."}
              </p>
            </div>
          ) : (
            <div className="fb-meeting-chat-messages" role="log" aria-label="Meeting chat messages">
              {chatGroups.map((group) => (
                <div key={group.id} className="fb-meeting-chat-group">
                  <p className="fb-meeting-chat-timestamp">{group.timestampLabel}</p>
                  <div className="fb-meeting-chat-bubbles">
                    {group.messages.map((message) => (
                      <div key={message.id} className="fb-meeting-chat-bubble">
                        {message.sender ? (
                          <p className="fb-meeting-chat-sender">{message.sender}</p>
                        ) : null}
                        <p className="fb-meeting-chat-text">{message.text}</p>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
              <div className="fb-meeting-chat-typing" aria-label="Someone is typing">
                <span />
                <span />
                <span />
              </div>
            </div>
          )}

          <form className="fb-meeting-chat-composer" onSubmit={handleSubmit}>
            <input
              type="text"
              className="fb-meeting-chat-input"
              placeholder="Type Something..."
              aria-label="Type a message"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              disabled={isWaiting}
            />
          </form>
        </div>
      </div>
    </aside>
  );
}
