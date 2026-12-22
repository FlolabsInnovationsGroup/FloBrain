"use client";

import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useLayoutEffect, useRef, type UIEvent } from "react";
import { apiErrorMessage } from "@/lib/api/common";
import {
  chatKeys,
  fetchChatMessages,
  flattenMessages,
  isPreviewableImage,
  type ChatMessage,
  type ChatMessagesData,
  type ChatMessagesPage,
} from "@/lib/api/chat";
import { AttachmentChip } from "./AttachmentChip";
import { ChatAvatar } from "./ChatAvatar";
import { ImageAttachment } from "./ImageAttachment";
import { LinkifiedText } from "./LinkifiedText";

type ChatThreadProps = {
  roomId: number;
  myId: string | null;
  /** user_id -> online, from the room detail (kept live by the socket). */
  online: Record<string, boolean>;
  /** Server-side text search (?q=); empty shows the live thread. */
  search: string;
};

const LOAD_OLDER_THRESHOLD_PX = 48;
const NEAR_BOTTOM_PX = 120;

export function formatMessageTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const now = new Date();
  const time = date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  if (date.toDateString() === now.toDateString()) return time;
  return `${date.toLocaleDateString(undefined, { month: "short", day: "numeric" })}, ${time}`;
}

function MessageItem({
  roomId,
  message,
  mine,
  online,
}: {
  roomId: number;
  message: ChatMessage;
  mine: boolean;
  online: boolean;
}) {
  const bot = message.sender_type === "bot";
  const label = `${mine ? "You" : message.sender_name} - ${formatMessageTime(message.created_at)}`;
  const avatar = <ChatAvatar initials={message.sender_initials} online={!mine && online} self={mine} size={mine ? 35 : 32} />;
  return (
    <article className={mine ? "fb-v2-chat-message-mine" : "fb-v2-chat-message-peer"} data-bot={bot || undefined}>
      <div className="fb-v2-chat-meta">
        {mine ? null : avatar}
        <p className="fb-v2-chat-meta-label">
          <time dateTime={message.created_at}>{label}</time>
          {!mine && online ? <span className="sr-only">, online</span> : null}
        </p>
        {mine ? avatar : null}
      </div>
      {message.content ? (
        <p className="fb-v2-chat-bubble fb-flochat-bubble">
          <LinkifiedText text={message.content} />
        </p>
      ) : null}
      {message.attachments.length > 0 ? (
        <ul className="fb-flochat-attachments" aria-label="Attachments">
          {message.attachments.map((attachment) =>
            isPreviewableImage(attachment) ? (
              <ImageAttachment key={attachment.id} roomId={roomId} attachment={attachment} />
            ) : (
              <AttachmentChip key={attachment.id} roomId={roomId} attachment={attachment} />
            )
          )}
        </ul>
      ) : null}
    </article>
  );
}

export function ChatThread({ roomId, myId, online, search }: ChatThreadProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const restoreRef = useRef<{ height: number; top: number } | null>(null);
  const lastIdRef = useRef<number | null>(null);
  const q = search.trim();

  const thread = useInfiniteQuery<
    ChatMessagesPage,
    Error,
    ChatMessagesData,
    ReturnType<typeof chatKeys.messages>,
    number | null
  >({
    queryKey: chatKeys.messages(roomId),
    queryFn: ({ pageParam }) => fetchChatMessages(roomId, { before: pageParam }),
    initialPageParam: null,
    getNextPageParam: (page) => (page.has_more ? page.next_before : undefined),
    enabled: !q,
  });

  const searchResults = useQuery({
    queryKey: chatKeys.search(roomId, q),
    queryFn: () => fetchChatMessages(roomId, { q, limit: 100 }),
    enabled: Boolean(q),
  });

  const messages = q ? (searchResults.data?.results ?? []) : flattenMessages(thread.data);
  const newestId = messages.length > 0 ? messages[messages.length - 1].id : null;
  const newestMine = messages.length > 0 && myId !== null && messages[messages.length - 1].sender_id === myId;

  useLayoutEffect(() => {
    const node = scrollRef.current;
    if (!node) return;
    const restore = restoreRef.current;
    if (restore && !thread.isFetchingNextPage) {
      // Older page prepended: keep the same messages in view.
      node.scrollTop = node.scrollHeight - restore.height + restore.top;
      restoreRef.current = null;
      return;
    }
    if (newestId !== lastIdRef.current) {
      const first = lastIdRef.current === null;
      const nearBottom = node.scrollHeight - node.scrollTop - node.clientHeight < NEAR_BOTTOM_PX;
      lastIdRef.current = newestId;
      if (first || nearBottom || newestMine) node.scrollTop = node.scrollHeight;
    }
  }, [newestId, newestMine, messages.length, thread.isFetchingNextPage]);

  function loadOlder() {
    const node = scrollRef.current;
    if (!thread.hasNextPage || thread.isFetchingNextPage) return;
    if (node) restoreRef.current = { height: node.scrollHeight, top: node.scrollTop };
    void thread.fetchNextPage();
  }

  function onScroll(event: UIEvent<HTMLDivElement>) {
    if (q) return;
    if (event.currentTarget.scrollTop < LOAD_OLDER_THRESHOLD_PX) loadOlder();
  }

  const active = q ? searchResults : thread;
  let body;
  if (active.isPending) {
    body = <p className="fb-v2-chat-empty">Loading messages…</p>;
  } else if (active.isError) {
    body = (
      <div className="fb-flochat-state" role="alert">
        <p className="fb-flochat-error">{apiErrorMessage(active.error, "Could not load messages.")}</p>
        <button type="button" className="fb-flochat-btn" onClick={() => void active.refetch()}>
          Try again
        </button>
      </div>
    );
  } else if (messages.length === 0) {
    body = (
      <p className="fb-v2-chat-empty">
        {q ? "No messages match your search." : "No messages yet. Say hello!"}
      </p>
    );
  } else {
    body = (
      <>
        {!q && thread.hasNextPage ? (
          <div className="fb-flochat-older">
            <button type="button" className="fb-flochat-btn" onClick={loadOlder} disabled={thread.isFetchingNextPage}>
              {thread.isFetchingNextPage ? "Loading older messages…" : "Load older messages"}
            </button>
          </div>
        ) : null}
        {!q && thread.isFetchNextPageError ? (
          <p className="fb-flochat-error" role="alert">
            Could not load older messages.
          </p>
        ) : null}
        {q ? (
          <p className="fb-flochat-muted" role="status">
            {messages.length} {messages.length === 1 ? "message matches" : "messages match"} your search.
          </p>
        ) : null}
        <ol className="fb-v2-chat-log" aria-label="Messages">
          {messages.map((message) => {
            const mine = myId !== null && message.sender_id === myId;
            return (
              <li key={message.id}>
                <MessageItem
                  roomId={roomId}
                  message={message}
                  mine={mine}
                  online={message.sender_id ? online[message.sender_id] === true : false}
                />
              </li>
            );
          })}
        </ol>
      </>
    );
  }

  return (
    <div
      ref={scrollRef}
      className="fb-v2-chat-thread"
      tabIndex={0}
      aria-label={q ? "Search results" : "Messages"}
      aria-busy={active.isFetching}
      onScroll={onScroll}
    >
      {body}
    </div>
  );
}
