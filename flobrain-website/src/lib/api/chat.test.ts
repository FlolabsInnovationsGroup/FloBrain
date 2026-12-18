import { QueryClient } from "@tanstack/react-query";
import { AxiosError, AxiosHeaders } from "axios";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { get, post, patch, del } = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
  del: vi.fn(),
}));

vi.mock("../axios", () => ({
  apiClient: { get, post, patch, delete: del },
  getApiBaseUrl: () => "https://api.example.com",
}));

import {
  addChatMembers,
  applyIncomingMessage,
  applyPresence,
  chatKeys,
  chatResourceDownloadPath,
  chatSocketUrl,
  createChatRoom,
  fetchChatImageBlob,
  fetchChatMessages,
  fetchChatTranscript,
  fetchOwnFiles,
  formatChatTranscript,
  isPreviewableImage,
  transcriptFileName,
  fetchChatRooms,
  flattenMessages,
  linkChatResource,
  mergeMessageIntoPages,
  openDirectRoom,
  removeChatMember,
  renameChatRoom,
  sendChatMessage,
  uploadChatAttachment,
  validateChatAttachment,
  type ChatMessage,
  type ChatMessagesData,
  type ChatRoomDetail,
  type ChatRoomSummary,
} from "./chat";
import { apiErrorMessage } from "./common";

function message(id: number, overrides: Partial<ChatMessage> = {}): ChatMessage {
  return {
    id,
    sender_id: "u1",
    sender_name: "Ana",
    sender_initials: "AN",
    sender_type: "user",
    content: `m${id}`,
    attachments: [],
    created_at: "2026-12-18T09:00:00Z",
    ...overrides,
  };
}

function axiosError(status: number, data: unknown) {
  const headers = new AxiosHeaders();
  return new AxiosError("fail", "ERR", { headers }, null, {
    status,
    statusText: "",
    headers: {},
    config: { headers },
    data,
  });
}

beforeEach(() => {
  get.mockReset();
  post.mockReset();
  patch.mockReset();
  del.mockReset();
});

describe("chat API requests", () => {
  it("lists rooms", async () => {
    get.mockResolvedValue({ data: [] });
    await expect(fetchChatRooms()).resolves.toEqual([]);
    expect(get).toHaveBeenCalledWith("/api/chat/rooms/");
  });

  it("creates a group room with trimmed title and member ids", async () => {
    post.mockResolvedValue({ data: { id: 1 } });
    await createChatRoom({ title: "  Design  ", member_ids: ["a", "b"] });
    expect(post).toHaveBeenCalledWith("/api/chat/rooms/", { title: "Design", member_ids: ["a", "b"] });
  });

  it("omits empty title and members", async () => {
    post.mockResolvedValue({ data: { id: 1 } });
    await createChatRoom({ title: " ", member_ids: [] });
    expect(post).toHaveBeenCalledWith("/api/chat/rooms/", {});
  });

  it("opens a direct room", async () => {
    post.mockResolvedValue({ data: { id: 2 } });
    await openDirectRoom("user-9");
    expect(post).toHaveBeenCalledWith("/api/chat/direct/", { user_id: "user-9" });
  });

  it("renames, adds and removes members", async () => {
    patch.mockResolvedValue({ data: {} });
    post.mockResolvedValue({ data: { added: [], already_members: [], room: {} } });
    del.mockResolvedValue({ data: null });
    await renameChatRoom(3, " New ");
    await addChatMembers(3, ["x"]);
    await removeChatMember(3, "x");
    expect(patch).toHaveBeenCalledWith("/api/chat/rooms/3/", { title: "New" });
    expect(post).toHaveBeenCalledWith("/api/chat/rooms/3/members/", { user_ids: ["x"] });
    expect(del).toHaveBeenCalledWith("/api/chat/rooms/3/members/x/");
  });

  it("fetches messages with before/limit/q", async () => {
    get.mockResolvedValue({ data: { results: [], has_more: false, next_before: null } });
    await fetchChatMessages(4, { before: 120, q: " hi " });
    expect(get).toHaveBeenCalledWith("/api/chat/rooms/4/messages/", { params: { limit: 50, before: 120, q: "hi" } });
    await fetchChatMessages(4);
    expect(get).toHaveBeenLastCalledWith("/api/chat/rooms/4/messages/", { params: { limit: 50 } });
  });

  it("sends a message over REST with attachment ids", async () => {
    post.mockResolvedValue({ data: message(1) });
    await sendChatMessage(4, { content: "hey", attachment_ids: [7] });
    expect(post).toHaveBeenCalledWith("/api/chat/rooms/4/messages/", { content: "hey", attachment_ids: [7] });
  });

  it("uploads attachments as multipart in the `file` field", async () => {
    post.mockResolvedValue({ data: { id: 5 } });
    const file = new File(["hello"], "notes.txt", { type: "text/plain" });
    await uploadChatAttachment(4, file);
    const [url, body, config] = post.mock.calls[0] as [string, FormData, { headers: Record<string, string> }];
    expect(url).toBe("/api/chat/rooms/4/attachments/");
    expect(body.get("file")).toBe(file);
    expect(config.headers["Content-Type"]).toBe("multipart/form-data");
  });

  it("links a document", async () => {
    post.mockResolvedValue({ data: { id: 1 } });
    await linkChatResource(4, { document_id: 9 });
    expect(post).toHaveBeenCalledWith("/api/chat/rooms/4/resources/", { document_id: 9 });
  });
});

describe("chat errors", () => {
  it("read field errors and detail messages in the standard shape", () => {
    expect(apiErrorMessage(axiosError(400, { non_field_errors: ["Message content cannot be empty"] }))).toBe(
      "Message content cannot be empty"
    );
    expect(apiErrorMessage(axiosError(403, { detail: "Only room admins can rename the room." }))).toBe(
      "Only room admins can rename the room."
    );
  });
});

describe("validateChatAttachment", () => {
  it("accepts allowed files", () => {
    expect(validateChatAttachment({ name: "a.PDF", size: 10 })).toBeNull();
  });
  it("rejects bad types, empty and oversized files", () => {
    expect(validateChatAttachment({ name: "a.exe", size: 10 })).toMatch(/not allowed/);
    expect(validateChatAttachment({ name: "noext", size: 10 })).toMatch(/not allowed/);
    expect(validateChatAttachment({ name: "a.txt", size: 0 })).toMatch(/empty/);
    expect(validateChatAttachment({ name: "a.png", size: 25 * 1024 * 1024 + 1 })).toMatch(/25 MB/);
  });
});

describe("chatSocketUrl", () => {
  it("maps https to wss and http to ws", () => {
    expect(chatSocketUrl(7)).toBe("wss://api.example.com/ws/chat/7/");
    expect(chatSocketUrl(7, "http://localhost:8000")).toBe("ws://localhost:8000/ws/chat/7/");
    expect(chatSocketUrl(7, "https://x.test/prefix/")).toBe("wss://x.test/prefix/ws/chat/7/");
  });
});

describe("cache helpers", () => {
  const data: ChatMessagesData = {
    pages: [
      { results: [message(3), message(4)], has_more: true, next_before: 3 },
      { results: [message(1), message(2)], has_more: false, next_before: null },
    ],
    pageParams: [null, 3],
  };

  it("flattens pages oldest to newest", () => {
    expect(flattenMessages(data).map((m) => m.id)).toEqual([1, 2, 3, 4]);
  });

  it("appends new messages once", () => {
    const merged = mergeMessageIntoPages(data, message(5));
    expect(flattenMessages(merged).map((m) => m.id)).toEqual([1, 2, 3, 4, 5]);
    expect(mergeMessageIntoPages(merged, message(5))).toBe(merged);
    expect(mergeMessageIntoPages(data, message(2))).toBe(data);
  });

  it("updates the thread and moves the room to the top of the list", () => {
    const qc = new QueryClient();
    const room = (id: number): ChatRoomSummary => ({
      id,
      title: `r${id}`,
      kind: "group",
      peer: null,
      member_count: 2,
      online_count: 0,
      last_message: null,
      created_at: "",
      updated_at: "",
    });
    qc.setQueryData(chatKeys.messages(2), data);
    qc.setQueryData(chatKeys.rooms(), [room(1), room(2)]);
    applyIncomingMessage(qc, 2, message(9));
    expect(flattenMessages(qc.getQueryData(chatKeys.messages(2))).at(-1)?.id).toBe(9);
    const rooms = qc.getQueryData<ChatRoomSummary[]>(chatKeys.rooms()) ?? [];
    expect(rooms.map((r) => r.id)).toEqual([2, 1]);
    expect(rooms[0].last_message?.id).toBe(9);
  });

  it("applies presence to members and the online count", () => {
    const qc = new QueryClient();
    const detail = {
      id: 1,
      title: "t",
      kind: "group",
      peer: null,
      online_count: 0,
      created_by: { id: "a", name: "A" },
      members: [
        { id: 1, user_id: "a", user_name: "A", handle: "@a", initials: "A", online: false, role: "admin", joined_at: "" },
        { id: 2, user_id: "b", user_name: "B", handle: "@b", initials: "B", online: false, role: "member", joined_at: "" },
      ],
      created_at: "",
      updated_at: "",
    } satisfies ChatRoomDetail;
    qc.setQueryData(chatKeys.room(1), detail);
    applyPresence(qc, 1, "b", true);
    const next = qc.getQueryData<ChatRoomDetail>(chatKeys.room(1));
    expect(next?.members[1].online).toBe(true);
    expect(next?.online_count).toBe(1);
  });
});

describe("print / export transcript", () => {
  it("passes valid from/to and drops malformed ones", async () => {
    get.mockResolvedValue({ data: { results: [], has_more: false, next_before: null } });
    await fetchChatMessages(4, { from: "2026-12-01", to: "2026-12-18" });
    expect(get).toHaveBeenLastCalledWith("/api/chat/rooms/4/messages/", {
      params: { limit: 50, from: "2026-12-01", to: "2026-12-18" },
    });
    await fetchChatMessages(4, { from: "12/01/2026", to: "2026-12-18&x=1" });
    expect(get).toHaveBeenLastCalledWith("/api/chat/rooms/4/messages/", { params: { limit: 50 } });
  });

  it("walks every page newest-first and returns messages oldest-first", async () => {
    get
      .mockResolvedValueOnce({ data: { results: [message(3), message(4)], has_more: true, next_before: 3 } })
      .mockResolvedValueOnce({ data: { results: [message(1), message(2)], has_more: false, next_before: null } });
    const out = await fetchChatTranscript(4, { from: "2026-12-01", to: "2026-12-02" });
    expect(out.messages.map((m) => m.id)).toEqual([1, 2, 3, 4]);
    expect(out.truncated).toBe(false);
    expect(get).toHaveBeenNthCalledWith(1, "/api/chat/rooms/4/messages/", {
      params: { limit: 100, from: "2026-12-01", to: "2026-12-02" },
    });
    expect(get).toHaveBeenNthCalledWith(2, "/api/chat/rooms/4/messages/", {
      params: { limit: 100, before: 3, from: "2026-12-01", to: "2026-12-02" },
    });
  });

  it("stops at the cap and flags truncation", async () => {
    get.mockImplementation(() =>
      Promise.resolve({ data: { results: [message(9), message(10)], has_more: true, next_before: 9 } })
    );
    const out = await fetchChatTranscript(4, { from: "2026-12-01", to: "2026-12-02" }, { max: 3 });
    expect(get).toHaveBeenCalledTimes(2);
    expect(out.truncated).toBe(true);
    expect(out.messages).toHaveLength(3);
  });

  it("formats plain text with options and never interprets HTML", () => {
    const m = { ...message(1), sender_name: "Bo", content: "<script>x</script>\nline 2" };
    m.attachments = [
      { id: 1, name: "a.pdf", size: 1, size_label: "1 B", content_type: "application/pdf", kind: "file", url: "" },
    ];
    const text = formatChatTranscript([m], {
      title: "Design",
      from: "2026-12-01",
      to: "2026-12-02",
      participants: ["Bo", "Me"],
      formatTime: () => "T",
    });
    expect(text).toContain("Conversation: Design");
    expect(text).toContain("Participants: Bo, Me");
    expect(text).toContain("[T] Bo:\n  <script>x</script>\n  line 2\n  [Attachment: a.pdf]");
    const bare = formatChatTranscript([m], {
      title: "Design",
      from: "2026-12-01",
      to: "2026-12-02",
      timestamps: false,
      attachments: false,
    });
    expect(bare).toContain("Bo:\n");
    expect(bare).not.toContain("[T]");
    expect(bare).not.toContain("Attachment");
    expect(bare).not.toContain("Participants");
    expect(formatChatTranscript([], { title: "x", from: "a", to: "b" })).toContain("No messages in this date range.");
  });

  it("builds safe file names", () => {
    expect(transcriptFileName("Design / Q4: ../plans", "2026-12-01", "2026-12-02")).toBe(
      "design-q4-plans-2026-12-01-to-2026-12-02.txt"
    );
    expect(transcriptFileName("???", "a", "b")).toBe("conversation-a-to-b.txt");
  });
});

describe("image previews and linked files", () => {
  it("only previews raster images within the size cap", () => {
    expect(isPreviewableImage({ content_type: "image/png", size: 10 })).toBe(true);
    expect(isPreviewableImage({ content_type: "IMAGE/WEBP", size: 10 })).toBe(true);
    expect(isPreviewableImage({ content_type: "image/svg+xml", size: 10 })).toBe(false);
    expect(isPreviewableImage({ content_type: "application/pdf", size: 10 })).toBe(false);
    expect(isPreviewableImage({ content_type: "image/png", size: 50 * 1024 * 1024 })).toBe(false);
  });

  it("fetches images as typed blobs and refuses other types", async () => {
    get.mockResolvedValue({ data: new Blob(["x"]) });
    const blob = await fetchChatImageBlob(4, { id: 7, content_type: "image/jpeg" });
    expect(blob.type).toBe("image/jpeg");
    expect(get).toHaveBeenCalledWith("/api/chat/rooms/4/attachments/7/download/", { responseType: "blob" });
    await expect(fetchChatImageBlob(4, { id: 7, content_type: "image/svg+xml" })).rejects.toThrow();
  });

  it("lists library files and builds the room download path", async () => {
    get.mockResolvedValue({ data: [] });
    await fetchOwnFiles();
    expect(get).toHaveBeenCalledWith("/api/docs/attachments/");
    expect(chatResourceDownloadPath(4, 9)).toBe("/api/chat/rooms/4/resources/9/download/");
  });

  it("links a library file by attachment_id", async () => {
    post.mockResolvedValue({ data: { id: 1 } });
    await linkChatResource(4, { attachment_id: 12 });
    expect(post).toHaveBeenCalledWith("/api/chat/rooms/4/resources/", { attachment_id: 12 });
  });
});
