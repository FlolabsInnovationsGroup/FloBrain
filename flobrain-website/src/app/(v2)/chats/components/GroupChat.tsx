"use client";

import { ShellImage } from "@/components/v2/ShellImage";
import { AddPeopleDialog, type AddPeopleDialogHandle } from "./AddPeopleDialog";
import { PrintDialog, type PrintDialogHandle } from "./PrintDialog";
import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
  type KeyboardEvent,
  type MouseEvent,
} from "react";

type ChatMessage = {
  id: string;
  initials: string;
  label: string;
  body: string;
  mine: boolean;
  online?: boolean;
};

const MESSAGE_BODY =
  "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt\nut labore et dolore magna aliqua. Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do";

type ChatMode = "group" | "direct";

const GROUP_MESSAGES: readonly ChatMessage[] = [
  {
    id: "cl-1",
    initials: "CL",
    label: "CL - 04-6-2026",
    body: MESSAGE_BODY,
    mine: true,
  },
  {
    id: "sf-1",
    initials: "SF",
    label: "SF - 04-5-2026",
    body: MESSAGE_BODY,
    mine: false,
  },
  {
    id: "cg-1",
    initials: "CG",
    label: "CG - 04-5-2026",
    body: MESSAGE_BODY,
    mine: false,
  },
  {
    id: "wd-1",
    initials: "WD",
    label: "WD - 04-6-2026",
    body: MESSAGE_BODY,
    mine: false,
    online: true,
  },
  {
    id: "ma-1",
    initials: "MA",
    label: "MA - 04-6-2026",
    body: MESSAGE_BODY,
    mine: false,
    online: true,
  },
];

const DIRECT_MESSAGES: readonly ChatMessage[] = [
  {
    id: "direct-cl-1",
    initials: "CL",
    label: "CL - 04-6-2026",
    body: MESSAGE_BODY,
    mine: true,
  },
  {
    id: "direct-sf-1",
    initials: "SF",
    label: "SF - 04-5-2026",
    body: MESSAGE_BODY,
    mine: false,
  },
  {
    id: "direct-cl-2",
    initials: "CL",
    label: "CL - 04-6-2026",
    body: MESSAGE_BODY,
    mine: true,
  },
  {
    id: "direct-wd-1",
    initials: "WD",
    label: "WD - 04-6-2026",
    body: MESSAGE_BODY,
    mine: false,
    online: true,
  },
  {
    id: "direct-cl-3",
    initials: "CL",
    label: "CL - 04-6-2026",
    body: MESSAGE_BODY,
    mine: true,
  },
];

const CHAT_ACTIONS = [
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
  {
    id: "add",
    label: "Add people",
    idle: { src: "/v2/chat/button-add.svg", width: 35.476, height: 36 },
  },
  {
    id: "print",
    label: "Print conversation",
    idle: { src: "/v2/chat/button-print.svg", width: 35.476, height: 36 },
  },
] as const;

function formatChatDate(date: Date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  return `${month}-${date.getDate()}-${date.getFullYear()}`;
}

function supportsScrollInitialTarget() {
  return (
    typeof CSS !== "undefined" &&
    typeof CSS.supports === "function" &&
    CSS.supports("scroll-initial-target", "nearest")
  );
}

function MessageAvatar({ message }: { message: ChatMessage }) {
  const src = message.mine
    ? "/v2/chat/avatar-self.svg"
    : message.initials === "SF"
      ? "/v2/chat/avatar-peer.svg"
      : "/v2/chat/avatar-member.svg";
  const size = message.mine ? 35 : 32;

  return (
    <span className="fb-v2-chat-avatar">
      <ShellImage src={src} width={size} height={size} alt="" />
      <span className="fb-v2-chat-initials" aria-hidden="true">
        {message.initials}
      </span>
      {message.online ? (
        <ShellImage
          className="fb-v2-chat-online"
          src="/v2/chat/status-online.svg"
          width={13}
          height={13}
          alt=""
        />
      ) : null}
    </span>
  );
}

export function GroupChat() {
  const searchId = useId();
  const messageId = useId();
  const [mode, setMode] = useState<ChatMode>("group");
  const [threads, setThreads] = useState<Record<ChatMode, ChatMessage[]>>(() => ({
    group: [...GROUP_MESSAGES],
    direct: [...DIRECT_MESSAGES],
  }));
  const [query, setQuery] = useState("");
  const [draft, setDraft] = useState("");
  const [announcement, setAnnouncement] = useState("");
  const didMount = useRef(false);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const addPeopleRef = useRef<AddPeopleDialogHandle>(null);
  const printRef = useRef<PrintDialogHandle>(null);
  const [peopleOpen, setPeopleOpen] = useState(false);
  const [printOpen, setPrintOpen] = useState(false);
  const messages = threads[mode];

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return messages;
    return messages.filter((message) => {
      const haystack = `${message.label}\n${message.body}`.toLowerCase();
      return haystack.includes(needle);
    });
  }, [messages, query]);

  const latestTarget = filtered.length > 0 ? "group-chat-latest" : "group-chat-empty";

  useEffect(() => {
    const target = document.getElementById(latestTarget);
    if (!target || typeof target.scrollIntoView !== "function") return;
    if (!didMount.current) {
      didMount.current = true;
      if (supportsScrollInitialTarget()) return;
    }
    target.scrollIntoView({ block: "end" });
  }, [latestTarget, filtered]);

  useEffect(() => {
    const needle = query.trim();
    if (!needle) return;
    const handle = window.setTimeout(() => {
      setAnnouncement(
        filtered.length === 0
          ? "No messages match your search."
          : `${filtered.length} messages match your search.`
      );
    }, 300);
    return () => window.clearTimeout(handle);
  }, [query, filtered.length]);

  function onSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
  }

  function onAttach(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setDraft((current) => (current.trim() ? `${current.trim()} (${file.name})` : file.name));
  }

  useEffect(() => {
    const field = composerRef.current;
    if (!field) return;
    field.style.height = "auto";
    field.style.height = `${field.scrollHeight}px`;
  }, [draft]);

  function onComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey) return;
    event.preventDefault();
    if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
    event.currentTarget.form?.requestSubmit();
  }

  function onSend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = draft.trim();
    if (!text) return;
    const sent: ChatMessage = {
      id: crypto.randomUUID(),
      initials: "CL",
      label: `CL - ${formatChatDate(new Date())}`,
      body: text,
      mine: true,
    };
    setThreads((current) => ({
      ...current,
      [mode]: [...current[mode], sent],
    }));
    setDraft("");
    setAnnouncement("Message sent.");
  }

  function onAction(id: (typeof CHAT_ACTIONS)[number]["id"]) {
    if (id === "print") {
      printRef.current?.open(mode);
      return;
    }
    if (id === "add") {
      addPeopleRef.current?.open();
      return;
    }
    if (id === "direct" || id === "group") {
      setMode(id);
      setQuery("");
    }
  }

  function onSkip(event: MouseEvent<HTMLAnchorElement>) {
    const target = document.getElementById(latestTarget);
    if (!target) return;
    event.preventDefault();
    target.focus();
    target.scrollIntoView({ block: "end" });
  }

  return (
    <div className="fb-v2-chat">
      <div className="fb-v2-chat-toolbar">
        <div className="fb-v2-chat-modes" role="toolbar" aria-label="Chat actions">
          {CHAT_ACTIONS.map((action) => {
            const selectable = action.id === "direct" || action.id === "group";
            const pressed = selectable ? mode === action.id : undefined;
            const art = selectable && pressed && "selected" in action ? action.selected : action.idle;
            return (
              <button
                key={action.id}
                type="button"
                className="fb-v2-chat-tool"
                aria-label={action.label}
                aria-pressed={pressed}
                aria-haspopup={action.id === "add" || action.id === "print" ? "dialog" : undefined}
                aria-expanded={
                  action.id === "add" ? peopleOpen : action.id === "print" ? printOpen : undefined
                }
                onClick={() => onAction(action.id)}
              >
                <ShellImage src={art.src} width={art.width} height={art.height} alt="" />
              </button>
            );
          })}
        </div>

        <form className="fb-v2-chat-search" role="search" onSubmit={onSearch}>
          <label className="sr-only" htmlFor={searchId}>
            {mode === "direct" ? "Search direct messages" : "Search group messages"}
          </label>
          <ShellImage src="/v2/chat/icon-search.svg" width={14.6} height={15.1478} alt="" />
          <input
            id={searchId}
            type="search"
            placeholder={mode === "direct" ? "Search Direct Messages" : "Search Group Messages"}
            value={query}
            autoComplete="off"
            onChange={(event) => setQuery(event.target.value)}
          />
        </form>
      </div>

      <header className="fb-v2-chat-header">
        {mode === "direct" ? (
          <div className="fb-v2-chat-identity">
            <span className="fb-v2-chat-avatar">
              <ShellImage src="/v2/chat/avatar-member.svg" width={32} height={32} alt="" />
              <span className="fb-v2-chat-initials" aria-hidden="true">
                CL
              </span>
              <ShellImage
                className="fb-v2-chat-online"
                src="/v2/chat/status-online.svg"
                width={13}
                height={13}
                alt=""
              />
            </span>
            <div>
              <h2 className="fb-v2-chat-title">Claudia C. Lopez</h2>
              <p className="fb-v2-chat-handle">@clopez - online</p>
            </div>
          </div>
        ) : (
          <div>
            <h2 className="fb-v2-chat-title">Welcome - group chat</h2>
            <p className="fb-v2-chat-subtitle">12 members, 3 online</p>
          </div>
        )}
        <div className="fb-v2-chat-header-actions">
          {mode === "group" ? <p className="fb-v2-chat-presence">Claudia Lopez</p> : null}
          <button type="button" className="fb-v2-chat-icon-btn" aria-label="More options">
            <ShellImage src="/v2/chat/icon-more.svg" width={19.6} height={3.6} alt="" />
          </button>
          <button
            type="button"
            className="fb-v2-chat-icon-btn fb-v2-chat-bell"
            aria-label="Notifications"
          >
            <ShellImage src="/v2/chat/icon-notifications.svg" width={24.75} height={21.5} alt="" />
          </button>
        </div>
      </header>

      <a className="fb-v2-chat-skip" href={`#${latestTarget}`} onClick={onSkip}>
        Skip to latest message
      </a>

      <div
        className="fb-v2-chat-thread"
        tabIndex={0}
        aria-label={mode === "direct" ? "Direct messages" : "Group messages"}
      >
        {filtered.length === 0 ? (
          <p id="group-chat-empty" className="fb-v2-chat-empty" tabIndex={-1}>
            No messages match your search.
          </p>
        ) : (
          <ol className="fb-v2-chat-log" aria-label="Messages">
            {filtered.map((message, index) => {
              const isLatest = index === filtered.length - 1;
              return (
                <li
                  key={message.id}
                  id={isLatest ? "group-chat-latest" : undefined}
                  className={isLatest ? "fb-v2-chat-latest" : undefined}
                  tabIndex={isLatest ? -1 : undefined}
                >
                  <article
                    className={message.mine ? "fb-v2-chat-message-mine" : "fb-v2-chat-message-peer"}
                  >
                    <div className="fb-v2-chat-meta">
                      {message.mine ? null : <MessageAvatar message={message} />}
                      <p className="fb-v2-chat-meta-label">
                        {message.label}
                        {message.online ? <span className="sr-only">, online</span> : null}
                      </p>
                      {message.mine ? <MessageAvatar message={message} /> : null}
                    </div>
                    <p className="fb-v2-chat-bubble">{message.body}</p>
                  </article>
                </li>
              );
            })}
          </ol>
        )}
      </div>

      <form className="fb-v2-chat-composer" onSubmit={onSend}>
        <label className="fb-v2-chat-attach">
          <ShellImage src="/v2/chat/icon-attach.svg" width={15.8426} height={18.3496} alt="" />
          <input type="file" aria-label="Attach a file" onChange={onAttach} />
        </label>
        <label className="sr-only" htmlFor={messageId}>
          Message
        </label>
        <textarea
          ref={composerRef}
          id={messageId}
          rows={1}
          placeholder="Message Welcome - chat..."
          value={draft}
          autoComplete="off"
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onComposerKeyDown}
        />
        <button
          type="submit"
          className="fb-v2-chat-send"
          aria-label="Send message"
          disabled={!draft.trim()}
        >
          <ShellImage src="/v2/chat/button-send.svg" width={49.7683} height={45} alt="" />
        </button>
      </form>

      <p className="sr-only" aria-live="polite" aria-atomic="true">
        {announcement}
      </p>

      <AddPeopleDialog
        ref={addPeopleRef}
        onOpenChange={setPeopleOpen}
        onStart={(kind, people) => {
          const names = people.map((person) => person.name).join(", ");
          setAnnouncement(
            kind === "direct"
              ? `Direct message with ${names} started.`
              : `Group chat started with ${names}.`
          );
        }}
      />
      <PrintDialog
        ref={printRef}
        onOpenChange={setPrintOpen}
        onPrint={(format) => {
          setAnnouncement(
            format === "pdf" ? "Opening the print dialog for a PDF." : "Opening the print dialog."
          );
        }}
      />
    </div>
  );
}
