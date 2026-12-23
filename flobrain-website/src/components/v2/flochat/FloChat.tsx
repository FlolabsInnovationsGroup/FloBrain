"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Printer, Users } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { ShellImage } from "@/components/v2/ShellImage";
import { useAuth } from "@/contexts/AuthContext";
import { useChatSocket, type ChatSocketStatus } from "@/hooks/useChatSocket";
import {
  chatKeys,
  fetchChatRoom,
  fetchChatRooms,
  type ChatRoomDetail,
  type ChatRoomKind,
  type ChatRoomSummary,
} from "@/lib/api/chat";
import { ChatAvatar } from "./ChatAvatar";
import { ChatComposer } from "./ChatComposer";
import { ChatThread } from "./ChatThread";
import { MembersPanel } from "./MembersPanel";
import { PeoplePickerDialog } from "./PeoplePickerDialog";
import { PrintDialog } from "./PrintDialog";
import { ResourcesPanel } from "./ResourcesPanel";
import { RoomList, roomLabel } from "./RoomList";
import { TypingIndicator } from "./TypingIndicator";
import "./FloChat.css";
import { apiErrorMessage } from "@/lib/api/common";

type Panel = "members" | "docs" | null;
type Picker = null | { type: "new" } | { type: "add"; roomId: number; memberIds: string[] };

const FILTERS = [
  {
    id: "direct",
    label: "Direct messages",
    idle: { src: "/v2/chat/button-direct.svg", width: 35.476, height: 36 },
    selected: { src: "/v2/chat/button-direct-selected.svg", width: 34.476, height: 35 },
  },
  {
    id: "group",
    label: "Group chat",
    idle: { src: "/v2/chat/button-group-idle.svg", width: 35.476, height: 36 },
    selected: { src: "/v2/chat/button-group.svg", width: 35.476, height: 36 },
  },
] as const;

const STATUS_TEXT: Partial<Record<ChatSocketStatus, string>> = {
  connecting: "Connecting…",
  reconnecting: "Reconnecting… Messages are still sent.",
  unauthorized: "Live updates are off. Sign in again to reconnect.",
};

function toSummary(room: ChatRoomDetail): ChatRoomSummary {
  return {
    id: room.id,
    title: room.title,
    kind: room.kind,
    peer: room.peer,
    member_count: room.members.length,
    online_count: room.online_count,
    last_message: null,
    created_at: room.created_at,
    updated_at: room.updated_at,
  };
}

function useDebounced(value: string, delay = 300): string {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const handle = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(handle);
  }, [value, delay]);
  return debounced;
}

export function FloChat() {
  const searchId = useId();
  const queryClient = useQueryClient();
  const { userId: myId } = useAuth();
  const [filter, setFilter] = useState<ChatRoomKind>("group");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [panel, setPanel] = useState<Panel>(null);
  const [picker, setPicker] = useState<Picker>(null);
  const [printOpen, setPrintOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [notice, setNotice] = useState("");
  const debouncedSearch = useDebounced(search);

  const rooms = useQuery({ queryKey: chatKeys.rooms(), queryFn: fetchChatRooms });

  const visible = (rooms.data ?? []).filter((room) => room.kind === filter);
  const selected = visible.find((room) => room.id === selectedId);
  const activeId = selected?.id ?? visible[0]?.id ?? null;

  const room = useQuery({
    queryKey: chatKeys.room(activeId ?? 0),
    queryFn: () => fetchChatRoom(activeId as number),
    enabled: activeId !== null,
  });

  const socket = useChatSocket({
    roomId: activeId,
    onRemoved: () => {
      setNotice("You are no longer a member of that conversation.");
      setSelectedId(null);
    },
    onRoomDeleted: () => {
      setNotice("That conversation was deleted.");
      setSelectedId(null);
    },
  });

  function selectRoom(id: number) {
    setSelectedId(id);
    setSearch("");
    setNotice("");
    setPrintOpen(false);
  }

  function onPicked(detail: ChatRoomDetail) {
    queryClient.setQueryData<ChatRoomSummary[]>(chatKeys.rooms(), (list) =>
      list && !list.some((r) => r.id === detail.id) ? [toSummary(detail), ...list] : list
    );
    setPicker(null);
    setFilter(detail.kind);
    selectRoom(detail.id);
  }

  const detail = room.data;
  const me = detail?.members.find((member) => member.user_id === myId);
  const online: Record<string, boolean> = {};
  for (const member of detail?.members ?? []) online[member.user_id] = member.online;
  const summary = rooms.data?.find((r) => r.id === activeId);
  const label = detail ? roomLabel(detail) : summary ? roomLabel(summary) : "";
  const statusText = activeId !== null ? STATUS_TEXT[socket.status] : undefined;

  return (
    <div className="fb-v2-chat fb-flochat">
      <div className="fb-v2-chat-toolbar">
        <div className="fb-v2-chat-modes" role="toolbar" aria-label="Chat actions">
          {FILTERS.map((action) => {
            const pressed = filter === action.id;
            const art = pressed ? action.selected : action.idle;
            return (
              <button
                key={action.id}
                type="button"
                className="fb-v2-chat-tool"
                aria-label={action.label}
                aria-pressed={pressed}
                onClick={() => {
                  setFilter(action.id);
                  setSearch("");
                }}
              >
                <ShellImage src={art.src} width={art.width} height={art.height} alt="" />
              </button>
            );
          })}
          <button
            type="button"
            className="fb-v2-chat-tool"
            aria-label="Add people"
            aria-haspopup="dialog"
            onClick={() =>
              detail && detail.kind === "group" && me?.role === "admin"
                ? setPicker({ type: "add", roomId: detail.id, memberIds: detail.members.map((m) => m.user_id) })
                : setPicker({ type: "new" })
            }
          >
            <ShellImage src="/v2/chat/button-add.svg" width={35.476} height={36} alt="" />
          </button>
        </div>

        <form className="fb-v2-chat-search" role="search" onSubmit={(event) => event.preventDefault()}>
          <label className="sr-only" htmlFor={searchId}>
            Search messages in this conversation
          </label>
          <ShellImage src="/v2/chat/icon-search.svg" width={14.6} height={15.1478} alt="" />
          <input
            id={searchId}
            type="search"
            placeholder={filter === "direct" ? "Search Direct Messages" : "Search Group Messages"}
            value={search}
            maxLength={200}
            autoComplete="off"
            disabled={activeId === null}
            onChange={(event) => setSearch(event.target.value)}
          />
        </form>
      </div>

      <div className="fb-flochat-body">
        <RoomList
          rooms={rooms.data}
          isPending={rooms.isPending}
          error={rooms.isError ? apiErrorMessage(rooms.error, "Could not load conversations.") : null}
          onRetry={() => void rooms.refetch()}
          activeId={activeId}
          filter={filter}
          myId={myId}
          onSelect={selectRoom}
          onNew={() => setPicker({ type: "new" })}
        />

        <section className="fb-flochat-main" aria-label="Conversation">
          {notice ? (
            <p className="fb-flochat-notice" role="status">
              {notice}
            </p>
          ) : null}

          {activeId === null ? (
            <div className="fb-flochat-state fb-flochat-empty-main">
              <p className="fb-flochat-muted">
                {rooms.isPending ? "Loading…" : "Pick a conversation or start a new one."}
              </p>
            </div>
          ) : (
            <>
              <header className="fb-v2-chat-header">
                {detail?.kind === "direct" && detail.peer ? (
                  <div className="fb-v2-chat-identity">
                    <ChatAvatar initials={detail.peer.initials} online={detail.peer.online} />
                    <div>
                      <h2 className="fb-v2-chat-title">{detail.peer.name}</h2>
                      <p className="fb-v2-chat-handle">
                        {detail.peer.handle} - {detail.peer.online ? "online" : "offline"}
                      </p>
                    </div>
                  </div>
                ) : (
                  <div>
                    <h2 className="fb-v2-chat-title">{label || "Loading…"}</h2>
                    {detail ? (
                      <p className="fb-v2-chat-subtitle">
                        {detail.members.length} members, {detail.online_count} online
                      </p>
                    ) : null}
                  </div>
                )}
                <div className="fb-v2-chat-header-actions">
                  {statusText ? (
                    <p className="fb-flochat-status" role="status">
                      {statusText}
                    </p>
                  ) : null}
                  <button
                    type="button"
                    className="fb-flochat-icon-btn"
                    aria-label="Print or export"
                    aria-haspopup="dialog"
                    disabled={!detail}
                    onClick={() => setPrintOpen(true)}
                  >
                    <Printer size={18} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    className="fb-flochat-icon-btn"
                    aria-label="Members"
                    aria-pressed={panel === "members"}
                    disabled={!detail}
                    onClick={() => setPanel((p) => (p === "members" ? null : "members"))}
                  >
                    <Users size={18} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    className="fb-flochat-icon-btn"
                    aria-label="Linked docs"
                    aria-pressed={panel === "docs"}
                    onClick={() => setPanel((p) => (p === "docs" ? null : "docs"))}
                  >
                    <FileText size={18} aria-hidden="true" />
                  </button>
                </div>
              </header>

              {room.isError ? (
                <div className="fb-flochat-state" role="alert">
                  <p className="fb-flochat-error">{apiErrorMessage(room.error, "Could not load this conversation.")}</p>
                  <button type="button" className="fb-flochat-btn" onClick={() => void room.refetch()}>
                    Try again
                  </button>
                </div>
              ) : null}

              <div className="fb-flochat-conversation">
                <div className="fb-flochat-thread-col">
                  <ChatThread key={activeId} roomId={activeId} myId={myId} online={online} search={debouncedSearch} />
                  <TypingIndicator users={socket.typingUsers} />
                  <ChatComposer
                    key={`composer-${activeId}`}
                    roomId={activeId}
                    roomLabel={label}
                    sendOverSocket={socket.sendMessage}
                    sendTyping={socket.sendTyping}
                    socketError={socket.lastError}
                    onDismissSocketError={socket.clearError}
                    disabled={socket.status === "removed" || socket.status === "deleted"}
                  />
                </div>
                {panel === "members" && detail ? (
                  <MembersPanel
                    key={`members-${detail.id}`}
                    room={detail}
                    myId={myId}
                    onAddPeople={() =>
                      setPicker({ type: "add", roomId: detail.id, memberIds: detail.members.map((m) => m.user_id) })
                    }
                    onGone={(reason) => {
                      setPanel(null);
                      setSelectedId(null);
                      setNotice(reason === "left" ? "You left the conversation." : "The group was deleted.");
                    }}
                    onClose={() => setPanel(null)}
                  />
                ) : null}
                {panel === "docs" ? (
                  <ResourcesPanel
                    key={`docs-${activeId}`}
                    roomId={activeId}
                    myId={myId}
                    isAdmin={me?.role === "admin"}
                    onClose={() => setPanel(null)}
                  />
                ) : null}
              </div>
            </>
          )}
        </section>
      </div>

      {detail ? (
        <PrintDialog
          key={`print-${detail.id}`}
          open={printOpen && detail.id === activeId}
          onOpenChange={setPrintOpen}
          roomId={detail.id}
          roomTitle={label}
          participants={detail.members.map((m) => m.user_name)}
        />
      ) : null}

      <PeoplePickerDialog
        open={picker !== null}
        onOpenChange={(open) => {
          if (!open) setPicker(null);
        }}
        myId={myId}
        mode={picker ?? { type: "new" }}
        onDone={onPicked}
      />
    </div>
  );
}
