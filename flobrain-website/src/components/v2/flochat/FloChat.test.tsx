import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

// Generous waits: the full suite runs many files in parallel.
const WAIT = { timeout: 5000 };

const api = vi.hoisted(() => ({
  fetchChatRooms: vi.fn(),
  fetchChatRoom: vi.fn(),
  fetchChatMessages: vi.fn(),
  sendChatMessage: vi.fn(),
}));

vi.mock("next/image", () => ({
  default: ({ alt, src }: { alt?: string; src?: string }) => <img alt={alt ?? ""} src={src} />,
}));
vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => ({ userId: "me" }),
  getAccessToken: () => null,
}));
vi.mock("@/lib/axios", () => ({ apiClient: {}, getApiBaseUrl: () => "http://localhost:8000" }));
vi.mock("@/lib/api/chat", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/chat")>()),
  ...api,
}));

import { FloChat } from "./FloChat";

const room = {
  id: 1,
  title: "Design",
  kind: "group" as const,
  peer: null,
  member_count: 2,
  online_count: 1,
  last_message: null,
  created_at: "2026-12-18T09:00:00Z",
  updated_at: "2026-12-18T09:00:00Z",
};

const detail = {
  ...room,
  created_by: { id: "me", name: "Me" },
  members: [
    { id: 1, user_id: "me", user_name: "Me Person", handle: "@me", initials: "MP", online: true, role: "admin", joined_at: "" },
    { id: 2, user_id: "bo", user_name: "Bo Lee", handle: "@bo", initials: "BL", online: true, role: "member", joined_at: "" },
  ],
};

function msg(id: number, sender: string, content: string) {
  return {
    id,
    sender_id: sender,
    sender_name: sender === "me" ? "Me Person" : "Bo Lee",
    sender_initials: sender === "me" ? "MP" : "BL",
    sender_type: "user",
    content,
    attachments: [],
    created_at: "2026-12-18T09:00:00Z",
  };
}

function renderChat() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <FloChat />
    </QueryClientProvider>
  );
}

beforeEach(() => {
  Object.values(api).forEach((fn) => fn.mockReset());
  api.fetchChatRooms.mockResolvedValue([room]);
  api.fetchChatRoom.mockResolvedValue(detail);
  api.fetchChatMessages.mockResolvedValue({
    results: [msg(1, "bo", "Hello <b>team</b> https://example.com")],
    has_more: true,
    next_before: 1,
  });
});

describe("FloChat", { timeout: 20000 }, () => {
  it("shows rooms, the header and messages as plain text", async () => {
    renderChat();
    expect(await screen.findByRole("heading", { name: "Design" }, WAIT)).toBeInTheDocument();
    expect(await screen.findByText("2 members, 1 online", undefined, WAIT)).toBeInTheDocument();
    const log = await screen.findByRole("list", { name: "Messages" }, WAIT);
    expect(within(log).getByRole("link", { name: "https://example.com" })).toHaveAttribute("rel", "noopener noreferrer");
    expect(within(log).getByText(/Hello <b>team<\/b>/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Load older messages" })).toBeInTheDocument();
  });

  it("loads older messages with next_before", async () => {
    renderChat();
    const button = await screen.findByRole("button", { name: "Load older messages" }, WAIT);
    api.fetchChatMessages.mockResolvedValueOnce({ results: [msg(0, "me", "first")], has_more: false, next_before: null });
    fireEvent.click(button);
    expect(await screen.findByText("first", undefined, WAIT)).toBeInTheDocument();
    expect(api.fetchChatMessages).toHaveBeenLastCalledWith(1, { before: 1 });
  });

  it("falls back to REST when the socket is not connected", async () => {
    api.sendChatMessage.mockResolvedValue(msg(2, "me", "Sent over REST"));
    renderChat();
    await screen.findByRole("list", { name: "Messages" }, WAIT);
    fireEvent.change(screen.getByRole("textbox", { name: "Message" }), { target: { value: "Sent over REST" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(
      () => expect(api.sendChatMessage).toHaveBeenCalledWith(1, { content: "Sent over REST", attachment_ids: [] }),
      WAIT
    );
    expect(await screen.findByText("Sent over REST", undefined, WAIT)).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Message" })).toHaveValue("");
  });

  it("shows an empty state with no rooms", async () => {
    api.fetchChatRooms.mockResolvedValue([]);
    renderChat();
    expect(await screen.findByText("No group chats yet.", undefined, WAIT)).toBeInTheDocument();
    expect(screen.getByText("Pick a conversation or start a new one.")).toBeInTheDocument();
  });

  it("shows an error state when rooms fail to load", async () => {
    api.fetchChatRooms.mockRejectedValue(new Error("Network down"));
    renderChat();
    expect(await screen.findByText("Network down", undefined, WAIT)).toBeInTheDocument();
  });
});
