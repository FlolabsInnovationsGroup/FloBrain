import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TeamRoomScreen } from "./TeamRoomScreen";
import { mockTeamRooms } from "./mockChats";
import { MOCK_REPLY_DELAY_MS } from "./useMockChat";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

const room = mockTeamRooms[0];

describe("TeamRoomScreen", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("opens on the AI chat tab and says what FloBrain can read", () => {
    render(<TeamRoomScreen room={room} />);
    expect(screen.getByRole("tab", { name: "AI chat" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Room chat" })).toHaveAttribute(
      "aria-selected",
      "false"
    );
    expect(screen.getByText("What FloBrain can see here")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("Ask FloBrain about this room...")).toBeInTheDocument();
  });

  it("switches to the room chat tab", () => {
    render(<TeamRoomScreen room={room} />);
    fireEvent.click(screen.getByRole("tab", { name: "Room chat" }));
    expect(screen.getByRole("tab", { name: "Room chat" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("Room resources")).toBeInTheDocument();
    expect(screen.queryByText("What FloBrain can see here")).not.toBeInTheDocument();
    expect(screen.getByPlaceholderText("Message your team room...")).toBeInTheDocument();
  });

  it("moves between tabs with the arrow keys", () => {
    render(<TeamRoomScreen room={room} />);
    fireEvent.keyDown(screen.getByRole("tablist"), { key: "ArrowLeft" });
    expect(screen.getByRole("tab", { name: "Room chat" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Room chat" })).toHaveFocus();
  });

  it("keeps each tab's thread separate", () => {
    render(<TeamRoomScreen room={room} />);
    fireEvent.click(screen.getByRole("button", { name: /Summarize our latest notes/ }));
    act(() => {
      vi.advanceTimersByTime(MOCK_REPLY_DELAY_MS);
    });
    expect(screen.getByText("Summarize our latest notes.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Room chat" }));
    expect(screen.queryByText("Summarize our latest notes.")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "AI chat" }));
    expect(screen.getByText("Summarize our latest notes.")).toBeInTheDocument();
  });

  it("stops a pending reply and gives the prompt back", () => {
    render(<TeamRoomScreen room={room} />);
    fireEvent.click(screen.getByRole("button", { name: /Summarize our latest notes/ }));
    fireEvent.click(screen.getByRole("button", { name: "Stop generating" }));
    act(() => {
      vi.advanceTimersByTime(MOCK_REPLY_DELAY_MS * 2);
    });
    expect(screen.getByLabelText("Message FloBrain")).toHaveValue("Summarize our latest notes.");
    expect(screen.queryByText(/FloBrain received/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send" })).toBeEnabled();
  });
});
