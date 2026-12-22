"use client";

import { Plus } from "lucide-react";
import type { ChatRoomKind, ChatRoomSummary } from "@/lib/api/chat";
import { ChatAvatar } from "./ChatAvatar";

type RoomListProps = {
  rooms: ChatRoomSummary[] | undefined;
  isPending: boolean;
  error: string | null;
  onRetry: () => void;
  activeId: number | null;
  filter: ChatRoomKind;
  myId: string | null;
  onSelect: (roomId: number) => void;
  onNew: () => void;
};

export function roomLabel(room: Pick<ChatRoomSummary, "kind" | "peer" | "title">): string {
  if (room.kind === "direct" && room.peer) return room.peer.name;
  return room.title || "Untitled group";
}

function preview(room: ChatRoomSummary, myId: string | null): string {
  const message = room.last_message;
  if (!message) return room.kind === "group" ? `${room.member_count} members` : "No messages yet";
  const who = message.sender_id && message.sender_id === myId ? "You" : message.sender_name;
  const body = message.content || (message.attachments.length > 0 ? `Sent ${message.attachments.length} file(s)` : "");
  return room.kind === "group" || who === "You" ? `${who}: ${body}` : body;
}

export function RoomList({ rooms, isPending, error, onRetry, activeId, filter, myId, onSelect, onNew }: RoomListProps) {
  const visible = (rooms ?? []).filter((room) => room.kind === filter);
  return (
    <nav className="fb-flochat-rooms" aria-label={filter === "direct" ? "Direct messages" : "Group chats"}>
      <div className="fb-flochat-rooms-head">
        <h2>{filter === "direct" ? "Direct messages" : "Group chats"}</h2>
        <button type="button" className="fb-flochat-icon-btn" aria-label="New conversation" onClick={onNew}>
          <Plus size={16} aria-hidden="true" />
        </button>
      </div>
      {isPending ? (
        <p className="fb-flochat-muted">Loading conversations…</p>
      ) : error ? (
        <div className="fb-flochat-state" role="alert">
          <p className="fb-flochat-error">{error}</p>
          <button type="button" className="fb-flochat-btn" onClick={onRetry}>
            Try again
          </button>
        </div>
      ) : visible.length === 0 ? (
        <div className="fb-flochat-state">
          <p className="fb-flochat-muted">
            {filter === "direct" ? "No direct messages yet." : "No group chats yet."}
          </p>
          <button type="button" className="fb-flochat-btn fb-flochat-btn-primary" onClick={onNew}>
            Start a conversation
          </button>
        </div>
      ) : (
        <ul>
          {visible.map((room) => {
            const label = roomLabel(room);
            const online = room.kind === "direct" ? room.peer?.online === true : false;
            return (
              <li key={room.id}>
                <button
                  type="button"
                  className={room.id === activeId ? "fb-flochat-room is-active" : "fb-flochat-room"}
                  aria-current={room.id === activeId ? "true" : undefined}
                  onClick={() => onSelect(room.id)}
                >
                  <ChatAvatar
                    initials={room.kind === "direct" && room.peer ? room.peer.initials : label.slice(0, 2).toUpperCase()}
                    online={online}
                  />
                  <span className="fb-flochat-person-id">
                    <span className="fb-flochat-person-name">
                      {label}
                      {online ? <span className="sr-only">, online</span> : null}
                    </span>
                    <span className="fb-flochat-muted fb-flochat-preview">{preview(room, myId)}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </nav>
  );
}
