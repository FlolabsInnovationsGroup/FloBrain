"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useEffect, useId, useState, type FormEvent } from "react";
import { fetchUserDirectory, usersKeys, type DirectoryUserApi } from "@/lib/api/users";
import {
  addChatMembers,
  chatKeys,
  createChatRoom,
  openDirectRoom,
  type ChatRoomDetail,
} from "@/lib/api/chat";
import { ChatAvatar } from "./ChatAvatar";
import { apiErrorMessage } from "@/lib/api/common";

type ConversationKind = "direct" | "group";

export type PeoplePickerDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  myId: string | null;
  /** "new": start a DM or a group. "add": add people to an existing group room. */
  mode: { type: "new" } | { type: "add"; roomId: number; memberIds: string[] };
  onDone: (room: ChatRoomDetail) => void;
};

const MAX_PICK = 50;

function useDebounced<T>(value: T, delay = 250): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const handle = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(handle);
  }, [value, delay]);
  return debounced;
}

export function PeoplePickerDialog({ open, onOpenChange, myId, mode, onDone }: PeoplePickerDialogProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fb-flochat-overlay" />
        <Dialog.Content className="fb-flochat-dialog" aria-describedby={undefined}>
          {open ? <PickerBody myId={myId} mode={mode} onDone={onDone} onCancel={() => onOpenChange(false)} /> : null}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function PickerBody({
  myId,
  mode,
  onDone,
  onCancel,
}: Omit<PeoplePickerDialogProps, "open" | "onOpenChange"> & { onCancel: () => void }) {
  const searchId = useId();
  const titleFieldId = useId();
  const queryClient = useQueryClient();
  const [kind, setKind] = useState<ConversationKind>(mode.type === "add" ? "group" : "direct");
  const [selected, setSelected] = useState<DirectoryUserApi[]>([]);
  const [search, setSearch] = useState("");
  const [title, setTitle] = useState("");
  const debounced = useDebounced(search.trim());
  const query = { search: debounced || undefined, page_size: 50 };

  const people = useQuery({
    queryKey: usersKeys.directory(query),
    queryFn: () => fetchUserDirectory(query),
    staleTime: 30_000,
  });

  const excluded = new Set<string>(mode.type === "add" ? mode.memberIds : []);
  if (myId) excluded.add(myId);
  const visible = (people.data?.results ?? []).filter((person) => !excluded.has(person.id));
  const selectedIds = new Set(selected.map((person) => person.id));

  const submit = useMutation({
    mutationFn: async (): Promise<ChatRoomDetail> => {
      const ids = selected.map((person) => person.id);
      if (mode.type === "add") return (await addChatMembers(mode.roomId, ids)).room;
      if (kind === "direct") return openDirectRoom(ids[0]);
      return createChatRoom({ title, member_ids: ids });
    },
    onSuccess: (room) => {
      queryClient.setQueryData(chatKeys.room(room.id), room);
      void queryClient.invalidateQueries({ queryKey: chatKeys.rooms() });
      onDone(room);
    },
  });

  function toggle(person: DirectoryUserApi) {
    setSelected((current) => {
      if (current.some((p) => p.id === person.id)) return current.filter((p) => p.id !== person.id);
      if (kind === "direct") return [person];
      return current.length >= MAX_PICK ? current : [...current, person];
    });
  }

  function chooseKind(next: ConversationKind) {
    setKind(next);
    if (next === "direct") setSelected((current) => current.slice(0, 1));
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (selected.length === 0 || submit.isPending) return;
    submit.mutate();
  }

  const heading = mode.type === "add" ? "Add people" : "New conversation";
  const action =
    mode.type === "add" ? "Add to room" : kind === "direct" ? "Start direct message" : "Start group chat";

  return (
    <form className="fb-flochat-dialog-body" onSubmit={onSubmit}>
      <div className="fb-flochat-dialog-head">
        <div>
          <Dialog.Title className="fb-v2-chat-people-title">{heading}</Dialog.Title>
          <p className="fb-v2-chat-people-intro">
            {mode.type === "add"
              ? "Choose people to add to this group chat."
              : "Start a direct message or create a group chat."}
          </p>
        </div>
        <Dialog.Close className="fb-flochat-icon-btn" aria-label="Close">
          <X size={16} aria-hidden="true" />
        </Dialog.Close>
      </div>

      {mode.type === "new" ? (
        <div className="fb-flochat-toggle" role="radiogroup" aria-label="Conversation type">
          <button type="button" role="radio" aria-checked={kind === "direct"} onClick={() => chooseKind("direct")}>
            Direct message
          </button>
          <button type="button" role="radio" aria-checked={kind === "group"} onClick={() => chooseKind("group")}>
            Group chat
          </button>
        </div>
      ) : null}

      {mode.type === "new" && kind === "group" ? (
        <div className="fb-flochat-field">
          <label htmlFor={titleFieldId}>Group name</label>
          <input
            id={titleFieldId}
            type="text"
            maxLength={255}
            value={title}
            placeholder="e.g. Design team"
            onChange={(event) => setTitle(event.target.value)}
          />
        </div>
      ) : null}

      {selected.length > 0 ? (
        <ul className="fb-flochat-chips" aria-label="Selected people">
          {selected.map((person) => (
            <li key={person.id}>
              <span className="fb-flochat-chip">
                {person.name}
                <button type="button" aria-label={`Remove ${person.name}`} onClick={() => toggle(person)}>
                  <X size={12} aria-hidden="true" />
                </button>
              </span>
            </li>
          ))}
        </ul>
      ) : null}

      <div className="fb-flochat-field">
        <label className="sr-only" htmlFor={searchId}>
          Search people
        </label>
        <input
          id={searchId}
          type="search"
          placeholder="Search people"
          autoComplete="off"
          maxLength={100}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>

      <div className="fb-flochat-people-list" aria-busy={people.isFetching}>
        {people.isPending ? (
          <p className="fb-flochat-muted">Loading people…</p>
        ) : people.isError ? (
          <p className="fb-flochat-error" role="alert">
            {apiErrorMessage(people.error, "Could not load people.")}
          </p>
        ) : visible.length === 0 ? (
          <p className="fb-flochat-muted">
            {debounced ? "No people match your search." : "No one else is in your teams yet."}
          </p>
        ) : (
          <ul aria-label="People">
            {visible.map((person) => {
              const checked = selectedIds.has(person.id);
              return (
                <li key={person.id}>
                  <label className={checked ? "fb-flochat-person is-selected" : "fb-flochat-person"}>
                    <input type="checkbox" checked={checked} onChange={() => toggle(person)} />
                    <ChatAvatar initials={person.initials} online={person.online} />
                    <span className="fb-flochat-person-id">
                      <span className="fb-flochat-person-name">
                        {person.name}
                        {person.online ? <span className="sr-only">, online</span> : null}
                      </span>
                      <span className="fb-flochat-muted">{person.handle}</span>
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {submit.isError ? (
        <p className="fb-flochat-error" role="alert">
          {apiErrorMessage(submit.error)}
        </p>
      ) : null}

      <div className="fb-flochat-dialog-actions">
        <button type="button" className="fb-flochat-btn" onClick={onCancel}>
          Cancel
        </button>
        <button
          type="submit"
          className="fb-flochat-btn fb-flochat-btn-primary"
          disabled={selected.length === 0 || submit.isPending}
        >
          {submit.isPending ? "Working…" : action}
        </button>
      </div>
    </form>
  );
}
