"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { UserPlus, X } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import {
  chatKeys,
  deleteChatRoom,
  removeChatMember,
  renameChatRoom,
  type ChatRoomDetail,
  type ChatRoomSummary,
} from "@/lib/api/chat";
import { ChatAvatar } from "./ChatAvatar";
import { apiErrorMessage } from "@/lib/api/common";

type MembersPanelProps = {
  room: ChatRoomDetail;
  myId: string | null;
  onAddPeople: () => void;
  /** Called after the current user left or deleted the room. */
  onGone: (reason: "left" | "deleted") => void;
  onClose: () => void;
};

export function MembersPanel({ room, myId, onAddPeople, onGone, onClose }: MembersPanelProps) {
  const queryClient = useQueryClient();
  const renameId = useId();
  const me = room.members.find((member) => member.user_id === myId);
  const isAdmin = me?.role === "admin";
  const isGroup = room.kind === "group";
  const [confirm, setConfirm] = useState<"leave" | "delete" | null>(null);
  const [title, setTitle] = useState(room.title);
  const [editing, setEditing] = useState(false);

  const forget = (reason: "left" | "deleted") => {
    queryClient.setQueryData<ChatRoomSummary[]>(chatKeys.rooms(), (rooms) => rooms?.filter((r) => r.id !== room.id));
    queryClient.removeQueries({ queryKey: chatKeys.room(room.id) });
    queryClient.removeQueries({ queryKey: chatKeys.messages(room.id) });
    void queryClient.invalidateQueries({ queryKey: chatKeys.rooms() });
    onGone(reason);
  };

  const remove = useMutation({
    mutationFn: (userId: string) => removeChatMember(room.id, userId),
    onSuccess: (_data, userId) => {
      if (userId === myId) {
        forget("left");
        return;
      }
      void queryClient.invalidateQueries({ queryKey: chatKeys.room(room.id) });
      void queryClient.invalidateQueries({ queryKey: chatKeys.rooms() });
    },
  });

  const destroy = useMutation({
    mutationFn: () => deleteChatRoom(room.id),
    onSuccess: () => forget("deleted"),
  });

  const rename = useMutation({
    mutationFn: (next: string) => renameChatRoom(room.id, next),
    onSuccess: (detail) => {
      queryClient.setQueryData(chatKeys.room(room.id), detail);
      queryClient.setQueryData<ChatRoomSummary[]>(chatKeys.rooms(), (rooms) =>
        rooms?.map((r) => (r.id === room.id ? { ...r, title: detail.title } : r))
      );
      setEditing(false);
    },
  });

  function onRename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = title.trim();
    if (!next || rename.isPending) return;
    rename.mutate(next);
  }

  const error = remove.error ?? destroy.error ?? rename.error;

  return (
    <aside className="fb-flochat-panel" aria-label="Members">
      <div className="fb-flochat-panel-head">
        <h3>Members ({room.members.length})</h3>
        <button type="button" className="fb-flochat-icon-btn" aria-label="Close members" onClick={onClose}>
          <X size={14} aria-hidden="true" />
        </button>
      </div>

      {isGroup && isAdmin ? (
        editing ? (
          <form className="fb-flochat-field" onSubmit={onRename}>
            <label htmlFor={renameId}>Room name</label>
            <input
              id={renameId}
              type="text"
              maxLength={255}
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
            <div className="fb-flochat-row">
              <button type="submit" className="fb-flochat-btn fb-flochat-btn-primary" disabled={rename.isPending}>
                Save
              </button>
              <button
                type="button"
                className="fb-flochat-btn"
                onClick={() => {
                  setEditing(false);
                  setTitle(room.title);
                }}
              >
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <div className="fb-flochat-row">
            <button type="button" className="fb-flochat-btn" onClick={onAddPeople}>
              <UserPlus size={14} aria-hidden="true" /> Add people
            </button>
            <button
              type="button"
              className="fb-flochat-btn"
              onClick={() => {
                setTitle(room.title);
                setEditing(true);
              }}
            >
              Rename
            </button>
          </div>
        )
      ) : null}

      <ul className="fb-flochat-members" aria-label="Room members">
        {room.members.map((member) => {
          const self = member.user_id === myId;
          return (
            <li key={member.user_id} className="fb-flochat-member">
              <ChatAvatar initials={member.initials} online={member.online} self={self} />
              <span className="fb-flochat-person-id">
                <span className="fb-flochat-person-name">
                  {member.user_name}
                  {self ? " (you)" : ""}
                  <span className="sr-only">{member.online ? ", online" : ", offline"}</span>
                </span>
                <span className="fb-flochat-muted">
                  {member.handle}
                  {member.role === "admin" && isGroup ? " · admin" : ""}
                </span>
              </span>
              {isGroup && isAdmin && !self ? (
                <button
                  type="button"
                  className="fb-flochat-icon-btn"
                  aria-label={`Remove ${member.user_name}`}
                  disabled={remove.isPending}
                  onClick={() => remove.mutate(member.user_id)}
                >
                  <X size={14} aria-hidden="true" />
                </button>
              ) : null}
            </li>
          );
        })}
      </ul>

      {error ? (
        <p className="fb-flochat-error" role="alert">
          {apiErrorMessage(error)}
        </p>
      ) : null}

      <div className="fb-flochat-danger">
        {confirm === null ? (
          <div className="fb-flochat-row">
            {myId ? (
              <button type="button" className="fb-flochat-btn" onClick={() => setConfirm("leave")}>
                {isGroup ? "Leave group" : "Leave conversation"}
              </button>
            ) : null}
            {isGroup && isAdmin ? (
              <button type="button" className="fb-flochat-btn fb-flochat-btn-danger" onClick={() => setConfirm("delete")}>
                Delete group
              </button>
            ) : null}
          </div>
        ) : (
          <div className="fb-flochat-confirm" role="group" aria-label="Confirm">
            <p>
              {confirm === "leave"
                ? "Leave this conversation? You will stop receiving its messages."
                : "Delete this group for everyone? This cannot be undone."}
            </p>
            <div className="fb-flochat-row">
              <button
                type="button"
                className="fb-flochat-btn fb-flochat-btn-danger"
                disabled={remove.isPending || destroy.isPending}
                onClick={() => {
                  if (confirm === "leave" && myId) remove.mutate(myId);
                  else if (confirm === "delete") destroy.mutate();
                }}
              >
                {confirm === "leave" ? "Leave" : "Delete"}
              </button>
              <button type="button" className="fb-flochat-btn" onClick={() => setConfirm(null)}>
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
