import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const WAIT = { timeout: 5000 };

const api = vi.hoisted(() => ({
  fetchChatTranscript: vi.fn(),
  fetchChatImageBlob: vi.fn(),
  fetchChatResources: vi.fn(),
  fetchChatResource: vi.fn(),
  fetchOwnDocuments: vi.fn(),
  fetchOwnFiles: vi.fn(),
  linkChatResource: vi.fn(),
  unlinkChatResource: vi.fn(),
}));
const common = vi.hoisted(() => ({ downloadFile: vi.fn() }));

vi.mock("@/lib/axios", () => ({ apiClient: {}, getApiBaseUrl: () => "http://localhost:8000" }));
vi.mock("@/lib/api/chat", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/chat")>()),
  ...api,
}));
vi.mock("@/lib/api/common", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/common")>()),
  ...common,
}));

import type { ChatAttachment, ChatMessage } from "@/lib/api/chat";
import { ImageAttachment } from "./ImageAttachment";
import { PrintDialog, validateRange } from "./PrintDialog";
import { ResourcesPanel } from "./ResourcesPanel";

function wrap(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

function msg(id: number, content: string): ChatMessage {
  return {
    id,
    sender_id: "bo",
    sender_name: "Bo Lee",
    sender_initials: "BL",
    sender_type: "user",
    content,
    attachments: [],
    created_at: "2026-12-18T09:00:00Z",
  };
}

function notFound() {
  const headers = new AxiosHeaders();
  return new AxiosError("fail", "ERR", { headers }, null, {
    status: 404,
    statusText: "",
    headers: {},
    config: { headers },
    data: { detail: "Resource not found." },
  });
}

const createObjectURL = vi.fn(() => "blob:mock");
const revokeObjectURL = vi.fn();

beforeEach(() => {
  Object.values(api).forEach((fn) => fn.mockReset());
  common.downloadFile.mockReset();
  createObjectURL.mockClear();
  revokeObjectURL.mockClear();
  vi.stubGlobal("URL", Object.assign(URL, { createObjectURL, revokeObjectURL }));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("PrintDialog", { timeout: 20000 }, () => {
  const now = () => new Date("2026-12-18T12:00:00Z");

  function open(onOpenChange = vi.fn()) {
    wrap(
      <PrintDialog
        open
        onOpenChange={onOpenChange}
        roomId={3}
        roomTitle="Design"
        participants={["Bo Lee", "Me Person"]}
        now={now}
      />
    );
    return onOpenChange;
  }

  it("validates the date range", () => {
    expect(validateRange("2026-12-01", "2026-12-02")).toBeNull();
    expect(validateRange("2026-12-03", "2026-12-02")).toMatch(/on or after/);
    expect(validateRange("", "2026-12-02")).toMatch(/Choose/);
  });

  it("defaults to the last 7 days and blocks a reversed range", () => {
    open();
    expect(screen.getByLabelText("Start date")).toHaveValue("2026-12-12");
    expect(screen.getByLabelText("End date")).toHaveValue("2026-12-18");
    fireEvent.change(screen.getByLabelText("Start date"), { target: { value: "2026-12-19" } });
    expect(screen.getByRole("alert")).toHaveTextContent("The end date must be on or after the start date.");
    expect(screen.getByRole("button", { name: "Print" })).toBeDisabled();
  });

  it("prints a plain-text view of the range", async () => {
    const print = vi.fn();
    vi.stubGlobal("print", print);
    api.fetchChatTranscript.mockResolvedValue({ messages: [msg(1, "<img src=x onerror=alert(1)>")], truncated: false });
    const onOpenChange = open();
    fireEvent.click(screen.getByRole("button", { name: "Print" }));
    const view = await screen.findByTestId("chat-print-view", undefined, WAIT);
    expect(api.fetchChatTranscript).toHaveBeenCalledWith(3, { from: "2026-12-12", to: "2026-12-18" });
    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(view.tagName).toBe("PRE");
    expect(view.textContent).toContain("Participants: Bo Lee, Me Person");
    expect(view.textContent).toContain("<img src=x onerror=alert(1)>");
    expect(view.querySelector("img")).toBeNull();
    await waitFor(() => expect(print).toHaveBeenCalled(), WAIT);
    fireEvent(window, new Event("afterprint"));
    await waitFor(() => expect(screen.queryByTestId("chat-print-view")).toBeNull(), WAIT);
  });

  it("downloads a .txt transcript and reports truncation", async () => {
    api.fetchChatTranscript.mockResolvedValue({ messages: [msg(1, "hello")], truncated: true });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    open();
    fireEvent.click(screen.getByLabelText("Download .txt"));
    fireEvent.click(screen.getByLabelText("Timestamps"));
    fireEvent.click(screen.getByRole("button", { name: "Download" }));
    expect(await screen.findByText(/Downloaded the newest 1 messages/, undefined, WAIT)).toBeInTheDocument();
    expect(click).toHaveBeenCalled();
    const blob = (createObjectURL.mock.calls[0] as unknown as [Blob])[0];
    expect(blob.type).toBe("text/plain;charset=utf-8");
    const text = await new Promise<string>((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.readAsText(blob);
    });
    expect(text).toContain("Bo Lee:\n  hello");
    expect(text).toContain("Only the newest 1 messages");
    click.mockRestore();
  });

  it("shows API errors", async () => {
    api.fetchChatTranscript.mockRejectedValue(new Error("Network down"));
    open();
    fireEvent.click(screen.getByRole("button", { name: "Print" }));
    expect(await screen.findByText("Network down", undefined, WAIT)).toBeInTheDocument();
  });
});

describe("ImageAttachment", { timeout: 20000 }, () => {
  const image: ChatAttachment = {
    id: 7,
    name: "shot.png",
    size: 10,
    size_label: "10 B",
    content_type: "image/png",
    kind: "image",
    url: "/api/chat/rooms/3/attachments/7/download/",
  };

  it("shows a thumbnail from a blob URL, opens it larger and revokes on unmount", async () => {
    api.fetchChatImageBlob.mockResolvedValue(new Blob(["x"], { type: "image/png" }));
    const view = wrap(
      <ul>
        <ImageAttachment roomId={3} attachment={image} />
      </ul>
    );
    const thumb = await screen.findByRole("img", { name: "shot.png" }, WAIT);
    expect(thumb).toHaveAttribute("src", "blob:mock");
    expect(api.fetchChatImageBlob).toHaveBeenCalledWith(3, image);
    fireEvent.click(screen.getByRole("button", { name: "View shot.png" }));
    const dialog = await screen.findByRole("dialog", undefined, WAIT);
    expect(within(dialog).getByRole("img", { name: "shot.png" })).toHaveAttribute("src", "blob:mock");
    view.unmount();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:mock");
  });

  it("falls back to the file chip when the image can't be fetched", async () => {
    api.fetchChatImageBlob.mockRejectedValue(new Error("nope"));
    wrap(
      <ul>
        <ImageAttachment roomId={3} attachment={image} />
      </ul>
    );
    expect(await screen.findByRole("button", { name: "Download shot.png" }, WAIT)).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
  });
});

describe("ResourcesPanel files", { timeout: 20000 }, () => {
  const linkedFile = {
    id: 5,
    resource_type: "attachment" as const,
    target_id: 12,
    title: "brief.pdf",
    updated_at: "2026-12-18T09:00:00Z",
    added_by: { id: "bo", name: "Bo Lee" },
    created_at: "2026-12-18T09:00:00Z",
  };

  beforeEach(() => {
    api.fetchOwnDocuments.mockResolvedValue([]);
    api.fetchOwnFiles.mockResolvedValue([
      { id: 12, name: "brief.pdf", file_url: null, is_favorite: false, created_at: "" },
      { id: 13, name: "budget.xlsx", file_url: null, is_favorite: false, created_at: "" },
    ]);
  });

  it("links one of my library files and hides already linked ones", async () => {
    api.fetchChatResources.mockResolvedValue([linkedFile]);
    api.linkChatResource.mockResolvedValue({ ...linkedFile, id: 6, target_id: 13, title: "budget.xlsx" });
    wrap(<ResourcesPanel roomId={3} myId="me" isAdmin={false} onClose={() => {}} />);
    const picker = await screen.findByLabelText("Link a file", undefined, WAIT);
    await screen.findByRole("option", { name: "budget.xlsx" }, WAIT);
    expect(screen.queryByRole("option", { name: "brief.pdf" })).toBeNull();
    fireEvent.change(picker, { target: { value: "13" } });
    const form = picker.closest("form") as HTMLFormElement;
    fireEvent.submit(form);
    await waitFor(() => expect(api.linkChatResource).toHaveBeenCalledWith(3, { attachment_id: 13 }), WAIT);
  });

  it("downloads a linked file through the room and explains a 404", async () => {
    api.fetchChatResources.mockResolvedValue([linkedFile]);
    common.downloadFile.mockRejectedValue(notFound());
    wrap(<ResourcesPanel roomId={3} myId="me" isAdmin={false} onClose={() => {}} />);
    fireEvent.click(await screen.findByRole("button", { name: "Download brief.pdf" }, WAIT));
    expect(await screen.findByText("This file is no longer available.", undefined, WAIT)).toBeInTheDocument();
    expect(common.downloadFile).toHaveBeenCalledWith("/api/chat/rooms/3/resources/5/download/", "brief.pdf");
  });
});
