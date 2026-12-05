"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import {
  ArrowRight,
  ClipboardCheck,
  FileText,
  Info,
  Lock,
  Sparkles,
  Users,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { ChatScreen } from "./ChatScreen";
import type { TeamRoom } from "./chatTypes";
import { useMockSession } from "./useMockChat";

export type RoomView = "ai" | "room";

const ROOM_VIEWS: { value: RoomView; label: string; icon: LucideIcon }[] = [
  { value: "room", label: "Room chat", icon: Users },
  { value: "ai", label: "AI chat", icon: Sparkles },
];

/** What the room's AI chat can read ("Team room, AI chat tab" frame). */
const AI_SOURCES = [
  { title: "Messages", text: "From this room's chat" },
  { title: "Tasks", text: "This room's task board" },
  { title: "Documents", text: "This room's knowledge base" },
];

function RoomTabs({
  view,
  onChange,
}: {
  view: RoomView;
  onChange: (view: RoomView, viaKeyboard?: boolean) => void;
}) {
  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    onChange(view === "room" ? "ai" : "room", true);
  }

  return (
    <div
      role="tablist"
      aria-label="Room views"
      className="fb-v2-chat-tabs"
      onKeyDown={handleKeyDown}
    >
      {ROOM_VIEWS.map(({ value, label, icon: Icon }) => (
        <button
          key={value}
          id={`fb-v2-room-tab-${value}`}
          type="button"
          role="tab"
          aria-selected={view === value}
          tabIndex={view === value ? 0 : -1}
          className="fb-v2-chat-tab"
          onClick={() => onChange(value)}
        >
          <Icon size={14} strokeWidth={2} aria-hidden="true" />
          {label}
        </button>
      ))}
    </div>
  );
}

/** The backend has no room chat or room AI chat yet, so both tabs use sample data and replies. */
export function TeamRoomScreen({
  room,
  initialView = "ai",
}: {
  room: TeamRoom;
  initialView?: RoomView;
}) {
  const [view, setView] = useState<RoomView>(initialView);
  // Each tab keeps its own thread, so switching tabs doesn't mix them.
  const roomSession = useMockSession();
  const aiSession = useMockSession();
  // The header is redrawn with each tab's screen, so keyboard focus has to be put back.
  const refocusTab = useRef(false);
  useEffect(() => {
    if (!refocusTab.current) return;
    refocusTab.current = false;
    document.getElementById(`fb-v2-room-tab-${view}`)?.focus();
  }, [view]);

  function changeView(next: RoomView, viaKeyboard = false) {
    refocusTab.current = viaKeyboard;
    setView(next);
  }

  const tabs = <RoomTabs view={view} onChange={changeView} />;
  const subtitle = `Team room · ${room.members.length} members`;
  const members = <p className="fb-v2-chat-members">Team members: {room.members.join(", ")}</p>;

  function suggestionCards(send: (text: string) => void) {
    return (
      <div className="fb-v2-chat-cards fb-v2-chat-cards-2">
        {room.suggestions.map((suggestion, index) => {
          const Icon = index === 0 ? FileText : ClipboardCheck;
          return (
            <button
              key={suggestion.id}
              type="button"
              className="fb-v2-chat-card fb-v2-chat-card-row"
              onClick={() => send(suggestion.prompt)}
            >
              <Icon size={16} aria-hidden="true" />
              <span className="fb-v2-chat-card-col">
                <span className="fb-v2-chat-card-title">{suggestion.title}</span>
                <span className="fb-v2-chat-card-text">Use this prompt</span>
              </span>
            </button>
          );
        })}
      </div>
    );
  }

  if (view === "ai") {
    return (
      <ChatScreen
        key="ai"
        session={aiSession}
        headerTabs={tabs}
        acceptsAudio
        title={room.name}
        subtitle={subtitle}
        workspace="Team workspace"
        composerPlaceholder="Ask FloBrain about this room..."
        renderWelcome={(send) => (
          <>
            <p className="fb-v2-chat-notice">
              <Lock size={14} aria-hidden="true" />
              <span>
                FloBrain answers only from this room&apos;s{" "}
                <strong>messages, tasks and documents</strong>. Your private chats and other rooms
                stay out.
              </span>
            </p>
            <h2 className="fb-v2-chat-hero">A shared space to think better.</h2>
            <p className="fb-v2-chat-lede">
              Ask a question, explore an idea, or catch up on the project.
            </p>
            {suggestionCards(send)}
            <section className="fb-v2-chat-section" aria-labelledby="fb-v2-room-sources">
              <p id="fb-v2-room-sources" className="fb-v2-chat-kicker">
                What FloBrain can see here
              </p>
              <ul className="fb-v2-chat-sources">
                {AI_SOURCES.map((source) => (
                  <li key={source.title} className="fb-v2-chat-source">
                    <p className="fb-v2-chat-card-title">{source.title}</p>
                    <p className="fb-v2-chat-card-text">{source.text}</p>
                  </li>
                ))}
              </ul>
            </section>
            {members}
          </>
        )}
      />
    );
  }

  return (
    <ChatScreen
      key="room"
      session={roomSession}
      headerTabs={tabs}
      acceptsAudio
      title={room.name}
      subtitle={subtitle}
      workspace="Team workspace"
      composerPlaceholder="Message your team room..."
      renderWelcome={(send) => (
        <>
          <p className="fb-v2-chat-notice">
            <Info size={14} aria-hidden="true" />
            Answers use only the files and conversations in this room.
          </p>
          <h2 className="fb-v2-chat-hero">A shared space to think better.</h2>
          <p className="fb-v2-chat-lede">
            Ask a question, explore an idea, or catch up on the project.
          </p>
          {suggestionCards(send)}
          <section className="fb-v2-chat-section" aria-labelledby="fb-v2-room-resources">
            <p id="fb-v2-room-resources" className="fb-v2-chat-kicker">
              Room resources
            </p>
            {room.resources.map((resource) => (
              <Link key={resource.id} href="/docs" className="fb-v2-chat-card fb-v2-chat-card-row">
                <FileText size={18} aria-hidden="true" />
                <span className="fb-v2-chat-card-col">
                  <span className="fb-v2-chat-card-title">{resource.title}</span>
                  <span className="fb-v2-chat-card-text">{resource.meta}</span>
                </span>
                <ArrowRight size={14} aria-hidden="true" />
              </Link>
            ))}
          </section>
          {members}
        </>
      )}
    />
  );
}
