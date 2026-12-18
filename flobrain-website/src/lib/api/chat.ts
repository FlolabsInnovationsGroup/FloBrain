/**
 * Flo-Chat (person-to-person team chat) API: /api/chat/*.
 * Not the AI chat (that lives under /ai-buddies).
 *
 * Shapes mirror flobrain-core/backend/chat/serializers.py, messaging.py and
 * attachments.py. Errors use the standard {"detail"} / {field: [msg]} shape;
 * read them with apiErrorMessage() from ./common.
 */

import type { InfiniteData, QueryClient } from "@tanstack/react-query";
import { apiClient, getApiBaseUrl } from "../axios";

// ─── Types ────────────────────────────────────────────────────────────────

export type ChatRoomKind = "group" | "direct";
export type ChatMemberRole = "admin" | "member";
export type ChatSenderType = "user" | "bot";

/** A person as Flo-Chat shows them (room `peer`). */
export type ChatPerson = {
  id: string;
  name: string;
  handle: string;
  initials: string;
  online: boolean;
};

export type ChatAttachment = {
  id: number;
  name: string;
  size: number;
  size_label: string;
  content_type: string;
  kind: "image" | "file";
  /** API path of the authenticated download (use downloadChatAttachment). */
  url: string;
};

export type ChatMessage = {
  id: number;
  /** null for FloBrain (bot) messages. */
  sender_id: string | null;
  sender_name: string;
  sender_initials: string;
  sender_type: ChatSenderType;
  content: string;
  attachments: ChatAttachment[];
  created_at: string;
};

export type ChatRoomSummary = {
  id: number;
  title: string;
  kind: ChatRoomKind;
  /** The other person in a direct message; null for group rooms. */
  peer: ChatPerson | null;
  member_count: number;
  online_count: number;
  last_message: ChatMessage | null;
  created_at: string;
  updated_at: string;
};

export type ChatRoomMember = {
  id: number;
  user_id: string;
  user_name: string;
  handle: string;
  initials: string;
  online: boolean;
  role: ChatMemberRole;
  joined_at: string;
};

export type ChatRoomDetail = {
  id: number;
  title: string;
  kind: ChatRoomKind;
  peer: ChatPerson | null;
  online_count: number;
  created_by: { id: string; name: string };
  members: ChatRoomMember[];
  created_at: string;
  updated_at: string;
};

export type ChatMessagesPage = {
  /** Oldest -> newest. */
  results: ChatMessage[];
  has_more: boolean;
  /** Pass as `before` to load the previous (older) page. */
  next_before: number | null;
};

export type ChatResourceType = "document" | "attachment";

export type ChatResource = {
  id: number;
  resource_type: ChatResourceType;
  target_id: number;
  title: string;
  updated_at: string;
  added_by: { id: string; name: string } | null;
  created_at: string;
};

export type ChatResourceDetail = ChatResource & {
  document: { title: string; content: string; updated_at: string } | null;
  attachment: { name: string; size: number | null; created_at: string } | null;
};

export type AddMembersResult = {
  added: string[];
  already_members: string[];
  room: ChatRoomDetail;
};

/** GET /api/docs/ (owner's documents), used to pick a doc to link. */
export type OwnDocument = {
  id: number;
  title: string;
  is_favorite: boolean;
  updated_at: string;
};

/** GET /api/docs/attachments/ (owner's library files), used to pick a file to link. */
export type OwnFile = {
  id: number;
  name: string;
  /** Owner-only download path (/api/docs/attachments/{id}/download/). */
  file_url: string | null;
  is_favorite: boolean;
  created_at: string;
};

// ─── Limits (backend settings / chat/attachments.py) ──────────────────────

/** CHAT_ATTACHMENT_MAX_BYTES default. */
export const CHAT_ATTACHMENT_MAX_BYTES = 25 * 1024 * 1024;
/** MAX_ATTACHMENTS_PER_MESSAGE. */
export const CHAT_MAX_ATTACHMENTS = 10;
/** CHAT_MESSAGE_MAX_LENGTH default. */
export const CHAT_MESSAGE_MAX_LENGTH = 4000;
/** tasks/collab_views.py ALLOWED_UPLOADS (checked by extension and magic bytes). */
export const CHAT_ALLOWED_EXTENSIONS = [
  "pdf",
  "png",
  "jpg",
  "jpeg",
  "gif",
  "webp",
  "docx",
  "xlsx",
  "pptx",
  "txt",
  "md",
  "csv",
] as const;
export const CHAT_ATTACHMENT_ACCEPT = CHAT_ALLOWED_EXTENSIONS.map((ext) => `.${ext}`).join(",");
export const CHAT_MESSAGES_PAGE_SIZE = 50;

/** Client-side pre-check; the server re-validates. Returns an error message or null. */
export function validateChatAttachment(file: Pick<File, "name" | "size">): string | null {
  const dot = file.name.lastIndexOf(".");
  const ext = dot >= 0 ? file.name.slice(dot + 1).toLowerCase() : "";
  if (!(CHAT_ALLOWED_EXTENSIONS as readonly string[]).includes(ext)) {
    return `${file.name}: file type not allowed. Allowed: ${CHAT_ALLOWED_EXTENSIONS.join(", ")}.`;
  }
  if (file.size === 0) return `${file.name} is empty.`;
  if (file.size > CHAT_ATTACHMENT_MAX_BYTES) {
    return `${file.name} is larger than ${CHAT_ATTACHMENT_MAX_BYTES / (1024 * 1024)} MB.`;
  }
  return null;
}

// ─── Query keys ───────────────────────────────────────────────────────────

export const chatKeys = {
  all: ["chat"] as const,
  rooms: () => ["chat", "rooms"] as const,
  room: (roomId: number) => ["chat", "room", roomId] as const,
  messages: (roomId: number) => ["chat", "messages", roomId] as const,
  search: (roomId: number, q: string) => ["chat", "search", roomId, q] as const,
  resources: (roomId: number) => ["chat", "resources", roomId] as const,
  resource: (roomId: number, resourceId: number) => ["chat", "resource", roomId, resourceId] as const,
  ownDocs: () => ["chat", "own-docs"] as const,
  ownFiles: () => ["chat", "own-files"] as const,
  imageBlob: (roomId: number, attachmentId: number) => ["chat", "image", roomId, attachmentId] as const,
};

// ─── Rooms ────────────────────────────────────────────────────────────────

export async function fetchChatRooms(): Promise<ChatRoomSummary[]> {
  const { data } = await apiClient.get<ChatRoomSummary[]>("/api/chat/rooms/");
  return data;
}

export async function createChatRoom(input: { title: string; member_ids: string[] }): Promise<ChatRoomDetail> {
  const body: { title?: string; member_ids?: string[] } = {};
  const title = input.title.trim();
  if (title) body.title = title.slice(0, 255);
  if (input.member_ids.length > 0) body.member_ids = input.member_ids;
  const { data } = await apiClient.post<ChatRoomDetail>("/api/chat/rooms/", body);
  return data;
}

export async function fetchChatRoom(roomId: number): Promise<ChatRoomDetail> {
  const { data } = await apiClient.get<ChatRoomDetail>(`/api/chat/rooms/${roomId}/`);
  return data;
}

export async function renameChatRoom(roomId: number, title: string): Promise<ChatRoomDetail> {
  const { data } = await apiClient.patch<ChatRoomDetail>(`/api/chat/rooms/${roomId}/`, {
    title: title.trim().slice(0, 255),
  });
  return data;
}

export async function deleteChatRoom(roomId: number): Promise<void> {
  await apiClient.delete(`/api/chat/rooms/${roomId}/`);
}

/** Opens (or creates) the direct-message room with one person. */
export async function openDirectRoom(userId: string): Promise<ChatRoomDetail> {
  const { data } = await apiClient.post<ChatRoomDetail>("/api/chat/direct/", { user_id: userId });
  return data;
}

// ─── Members ──────────────────────────────────────────────────────────────

export async function addChatMembers(roomId: number, userIds: string[]): Promise<AddMembersResult> {
  const { data } = await apiClient.post<AddMembersResult>(`/api/chat/rooms/${roomId}/members/`, {
    user_ids: userIds,
  });
  return data;
}

/** Removes a member (admins) or leaves the room (own id). */
export async function removeChatMember(roomId: number, userId: string): Promise<void> {
  await apiClient.delete(`/api/chat/rooms/${roomId}/members/${encodeURIComponent(userId)}/`);
}

// ─── Messages ─────────────────────────────────────────────────────────────

/** Backend MESSAGES_MAX_LIMIT. */
export const CHAT_MESSAGES_MAX_LIMIT = 100;

const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;

export async function fetchChatMessages(
  roomId: number,
  params: { before?: number | null; limit?: number; q?: string; from?: string; to?: string } = {}
): Promise<ChatMessagesPage> {
  const query: Record<string, string | number> = { limit: params.limit ?? CHAT_MESSAGES_PAGE_SIZE };
  if (params.before) query.before = params.before;
  const q = params.q?.trim();
  if (q) query.q = q.slice(0, 200);
  // Inclusive YYYY-MM-DD bounds (server time zone); anything else is dropped.
  if (params.from && ISO_DAY.test(params.from)) query.from = params.from;
  if (params.to && ISO_DAY.test(params.to)) query.to = params.to;
  const { data } = await apiClient.get<ChatMessagesPage>(`/api/chat/rooms/${roomId}/messages/`, {
    params: query,
  });
  return data;
}

/** REST twin of the socket send (used when the socket is down). */
export async function sendChatMessage(
  roomId: number,
  input: { content: string; attachment_ids?: number[] }
): Promise<ChatMessage> {
  const { data } = await apiClient.post<ChatMessage>(`/api/chat/rooms/${roomId}/messages/`, {
    content: input.content,
    attachment_ids: input.attachment_ids ?? [],
  });
  return data;
}

// ─── Transcript (print / export) ──────────────────────────────────────────

/** Most messages one export collects (pages of CHAT_MESSAGES_MAX_LIMIT). */
export const CHAT_TRANSCRIPT_MAX_MESSAGES = 2000;

export type ChatTranscript = {
  /** Oldest -> newest. */
  messages: ChatMessage[];
  /** True when the range held more than `max` messages (the newest are kept). */
  truncated: boolean;
};

/**
 * Every message between `from` and `to` (inclusive days), newest pages first,
 * stopping at `max` messages.
 */
export async function fetchChatTranscript(
  roomId: number,
  range: { from: string; to: string },
  options: { max?: number; signal?: AbortSignal } = {}
): Promise<ChatTranscript> {
  const max = Math.max(1, options.max ?? CHAT_TRANSCRIPT_MAX_MESSAGES);
  const pages: ChatMessage[][] = [];
  let count = 0;
  let before: number | null = null;
  let truncated = false;
  for (;;) {
    if (options.signal?.aborted) throw new DOMException("Export cancelled.", "AbortError");
    const page = await fetchChatMessages(roomId, {
      before,
      limit: CHAT_MESSAGES_MAX_LIMIT,
      from: range.from,
      to: range.to,
    });
    pages.push(page.results);
    count += page.results.length;
    if (!page.has_more || page.next_before === null) break;
    if (count >= max) {
      truncated = true;
      break;
    }
    before = page.next_before;
  }
  const messages: ChatMessage[] = [];
  for (let i = pages.length - 1; i >= 0; i -= 1) messages.push(...pages[i]);
  if (messages.length > max) {
    truncated = true;
    messages.splice(0, messages.length - max);
  }
  return { messages, truncated };
}

export type TranscriptOptions = {
  title: string;
  from: string;
  to: string;
  truncated?: boolean;
  timestamps?: boolean;
  attachments?: boolean;
  /** Names to list under "Participants"; omitted when undefined. */
  participants?: string[];
  formatTime?: (iso: string) => string;
};

function defaultTranscriptTime(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? iso : date.toLocaleString();
}

/** Plain-text transcript. Never HTML: callers put it in a text node or a text/plain Blob. */
export function formatChatTranscript(messages: ChatMessage[], options: TranscriptOptions): string {
  const time = options.formatTime ?? defaultTranscriptTime;
  const lines = [`Conversation: ${options.title}`, `Dates: ${options.from} to ${options.to} (UTC)`];
  if (options.participants) lines.push(`Participants: ${options.participants.join(", ") || "none"}`);
  if (options.truncated) lines.push(`Only the newest ${messages.length} messages in this range are included.`);
  lines.push("");
  if (messages.length === 0) lines.push("No messages in this date range.");
  for (const message of messages) {
    lines.push(options.timestamps === false ? `${message.sender_name}:` : `[${time(message.created_at)}] ${message.sender_name}:`);
    if (message.content) lines.push(...message.content.split(/\r?\n/).map((line) => `  ${line}`));
    if (options.attachments !== false) {
      for (const attachment of message.attachments) lines.push(`  [Attachment: ${attachment.name}]`);
    }
    lines.push("");
  }
  return lines.join("\n");
}

/** A safe .txt file name: "<title>-<from>-to-<to>.txt". */
export function transcriptFileName(title: string, from: string, to: string): string {
  const slug =
    title
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 60) || "conversation";
  return `${slug}-${from}-to-${to}.txt`;
}

// ─── Attachments ──────────────────────────────────────────────────────────

export async function uploadChatAttachment(
  roomId: number,
  file: File,
  onProgress?: (fraction: number) => void
): Promise<ChatAttachment> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await apiClient.post<ChatAttachment>(`/api/chat/rooms/${roomId}/attachments/`, form, {
    // apiClient defaults to JSON; this lets the browser set the multipart boundary.
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (event) => {
      if (onProgress && event.total) onProgress(event.loaded / event.total);
    },
  });
  return data;
}

/** chat/attachments.py INLINE_TYPES: raster images only (never SVG). */
export const CHAT_INLINE_IMAGE_TYPES: readonly string[] = ["image/png", "image/jpeg", "image/gif", "image/webp"];
/** Bigger images are shown as file chips instead of being fetched for a preview. */
export const CHAT_PREVIEW_MAX_BYTES = 10 * 1024 * 1024;

export function isPreviewableImage(attachment: Pick<ChatAttachment, "content_type" | "size">): boolean {
  return (
    CHAT_INLINE_IMAGE_TYPES.includes(attachment.content_type.toLowerCase()) &&
    attachment.size > 0 &&
    attachment.size <= CHAT_PREVIEW_MAX_BYTES
  );
}

/** The image bytes through the authenticated download endpoint, typed from our allowlist. */
export async function fetchChatImageBlob(roomId: number, attachment: Pick<ChatAttachment, "id" | "content_type">): Promise<Blob> {
  const type = attachment.content_type.toLowerCase();
  if (!CHAT_INLINE_IMAGE_TYPES.includes(type)) throw new Error("Not a previewable image.");
  const { data } = await apiClient.get<Blob>(chatAttachmentPath(roomId, attachment.id), { responseType: "blob" });
  return new Blob([data], { type });
}

/** Only follow the API path the server gave us for this room's attachment. */
export function chatAttachmentPath(roomId: number, attachmentId: number): string {
  return `/api/chat/rooms/${roomId}/attachments/${attachmentId}/download/`;
}

// ─── Linked resources ─────────────────────────────────────────────────────

export async function fetchChatResources(roomId: number): Promise<ChatResource[]> {
  const { data } = await apiClient.get<ChatResource[]>(`/api/chat/rooms/${roomId}/resources/`);
  return data;
}

export async function fetchChatResource(roomId: number, resourceId: number): Promise<ChatResourceDetail> {
  const { data } = await apiClient.get<ChatResourceDetail>(`/api/chat/rooms/${roomId}/resources/${resourceId}/`);
  return data;
}

export async function linkChatResource(
  roomId: number,
  target: { document_id: number } | { attachment_id: number }
): Promise<ChatResource> {
  const { data } = await apiClient.post<ChatResource>(`/api/chat/rooms/${roomId}/resources/`, target);
  return data;
}

export async function unlinkChatResource(roomId: number, resourceId: number): Promise<void> {
  await apiClient.delete(`/api/chat/rooms/${roomId}/resources/${resourceId}/`);
}

export async function fetchOwnDocuments(): Promise<OwnDocument[]> {
  const { data } = await apiClient.get<OwnDocument[]>("/api/docs/");
  return data;
}

/** The caller's docs-library files (owner-only list). */
export async function fetchOwnFiles(): Promise<OwnFile[]> {
  const { data } = await apiClient.get<OwnFile[]>("/api/docs/attachments/");
  return data;
}

/** Members-only download of a library file linked into the room. */
export function chatResourceDownloadPath(roomId: number, resourceId: number): string {
  return `/api/chat/rooms/${roomId}/resources/${resourceId}/download/`;
}

// ─── WebSocket ────────────────────────────────────────────────────────────

/** ws(s)://<api host>/ws/chat/<room>/ (token is appended by the hook). */
export function chatSocketUrl(roomId: number, baseUrl: string = getApiBaseUrl()): string {
  const url = new URL(baseUrl);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  const prefix = url.pathname.replace(/\/$/, "");
  url.pathname = `${prefix}/ws/chat/${roomId}/`;
  url.search = "";
  url.hash = "";
  return url.toString();
}

// ─── Cache helpers ────────────────────────────────────────────────────────

export type ChatMessagesData = InfiniteData<ChatMessagesPage, number | null>;

/** All messages oldest -> newest (pages[0] is the newest page). */
export function flattenMessages(data: ChatMessagesData | undefined): ChatMessage[] {
  if (!data) return [];
  const out: ChatMessage[] = [];
  for (let i = data.pages.length - 1; i >= 0; i -= 1) out.push(...data.pages[i].results);
  return out;
}

/** Adds a message to the newest page unless it is already cached. */
export function mergeMessageIntoPages(data: ChatMessagesData | undefined, message: ChatMessage): ChatMessagesData | undefined {
  if (!data || data.pages.length === 0) return data;
  if (data.pages.some((page) => page.results.some((m) => m.id === message.id))) return data;
  const [newest, ...rest] = data.pages;
  const results = [...newest.results, message].sort((a, b) => a.id - b.id);
  return { ...data, pages: [{ ...newest, results }, ...rest] };
}

/** Puts a new message in the thread cache and bumps the room in the list. */
export function applyIncomingMessage(queryClient: QueryClient, roomId: number, message: ChatMessage): void {
  queryClient.setQueryData<ChatMessagesData>(chatKeys.messages(roomId), (data) => mergeMessageIntoPages(data, message));
  queryClient.setQueryData<ChatRoomSummary[]>(chatKeys.rooms(), (rooms) => {
    if (!rooms) return rooms;
    const index = rooms.findIndex((room) => room.id === roomId);
    if (index < 0) return rooms;
    const current = rooms[index];
    if (current.last_message && current.last_message.id >= message.id) return rooms;
    const updated: ChatRoomSummary = { ...current, last_message: message, updated_at: message.created_at };
    return [updated, ...rooms.slice(0, index), ...rooms.slice(index + 1)];
  });
}

/** Applies a presence.updated frame to the cached room and list. */
export function applyPresence(queryClient: QueryClient, roomId: number, userId: string, online: boolean): void {
  queryClient.setQueryData<ChatRoomDetail>(chatKeys.room(roomId), (room) => {
    if (!room) return room;
    const members = room.members.map((m) => (m.user_id === userId ? { ...m, online } : m));
    const peer = room.peer && room.peer.id === userId ? { ...room.peer, online } : room.peer;
    return { ...room, members, peer, online_count: members.filter((m) => m.online).length };
  });
  queryClient.setQueryData<ChatRoomSummary[]>(chatKeys.rooms(), (rooms) =>
    rooms?.map((room) =>
      room.id === roomId && room.peer && room.peer.id === userId ? { ...room, peer: { ...room.peer, online } } : room
    )
  );
}
