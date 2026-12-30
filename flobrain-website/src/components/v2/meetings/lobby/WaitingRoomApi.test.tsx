import { act, render, screen, waitFor } from "@testing-library/react";
import { usePathname, useRouter } from "next/navigation";
import type { Mock } from "vitest";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  fetchWaitingRoom: vi.fn(),
  joinWaitingRoom: vi.fn(),
  leaveWaitingRoom: vi.fn(),
}));

vi.mock("@/contexts/AuthContext", () => ({ getAccessToken: () => "tok" }));
vi.mock("@/lib/axios", () => ({
  apiClient: {},
  getApiBaseUrl: () => "http://localhost:8000",
}));
vi.mock("@/lib/api/meetings", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/meetings")>();
  return { ...actual, ...api };
});

import { MOCK_MEETING_LOBBY } from "./lobbyMockData";
import type { MeetingLobbyData } from "./lobbyTypes";
import { MeetingLobbyLayout } from "./MeetingLobbyLayout";
import { MeetingLobbyProvider } from "./MeetingLobbyProvider";
import { WaitingRoom } from "./WaitingRoom";

class FakeSocket {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 3;
  static instances: FakeSocket[] = [];
  readyState = FakeSocket.CONNECTING;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: unknown }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  onerror: (() => void) | null = null;
  closedWith: number | null = null;
  constructor(public url: string) {
    FakeSocket.instances.push(this);
  }
  close(code: number) {
    this.closedWith = code;
    this.readyState = FakeSocket.CLOSED;
  }
  open() {
    this.readyState = FakeSocket.OPEN;
    this.onopen?.();
  }
  receive(frame: unknown) {
    this.onmessage?.({ data: JSON.stringify(frame) });
  }
}

const waitingPayload = {
  server_time: "2026-12-04T11:06:00+00:00",
  current_meeting: {
    title: "Multi-Modal Perception",
    started_at: "2026-12-04T10:30:00+00:00",
    scheduled_end_at: "2026-12-04T11:00:00+00:00",
  },
  estimated_wait_minutes: 5,
  participants: [
    { id: "me", name: "Kendra Avery", initials: "KA", is_you: true },
    { id: "dina", name: "Dina Tarek", initials: "DT", is_you: false },
  ],
  invited_count: 5,
};

const lobbyWithNumericId: MeetingLobbyData = {
  ...MOCK_MEETING_LOBBY,
  meeting: {
    ...MOCK_MEETING_LOBBY.meeting,
    id: "42",
    startsAt: "2026-12-04T11:00:00+00:00",
  },
};

const BASE = "/meetings/42";
let push: Mock;

beforeEach(() => {
  api.fetchWaitingRoom.mockReset().mockResolvedValue(waitingPayload);
  api.joinWaitingRoom.mockReset().mockResolvedValue(waitingPayload);
  api.leaveWaitingRoom.mockReset().mockResolvedValue(undefined);
  FakeSocket.instances = [];
  vi.stubGlobal("WebSocket", FakeSocket);

  push = vi.fn();
  vi.mocked(useRouter).mockReturnValue({
    push,
    replace: vi.fn(),
    back: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
    prefetch: vi.fn(),
  } as unknown as ReturnType<typeof useRouter>);
  vi.mocked(usePathname).mockReturnValue(`${BASE}/waiting`);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function renderWaiting() {
  return render(
    <MeetingLobbyProvider lobby={lobbyWithNumericId}>
      <MeetingLobbyLayout>
        <WaitingRoom />
      </MeetingLobbyLayout>
    </MeetingLobbyProvider>
  );
}

describe("Waiting room API integration", () => {
  it("loads the waiting list, joins and renders live updates", async () => {
    renderWaiting();

    await waitFor(() => {
      expect(screen.getByText("Waiting (2 of 5)")).toBeInTheDocument();
    });
    expect(screen.getByText("You · Dina Tarek")).toBeInTheDocument();
    expect(api.fetchWaitingRoom).toHaveBeenCalledWith("42", "2026-12-04T11:00:00+00:00");
    expect(api.joinWaitingRoom).toHaveBeenCalledWith("42", "2026-12-04T11:00:00+00:00");

    const socket = FakeSocket.instances[0];
    expect(socket.url).toContain("/ws/meetings/42/waiting-room/");
    expect(socket.url).toContain("token=tok");

    act(() => {
      socket.open();
      socket.receive({
        event: "waiting_room.updated",
        ...waitingPayload,
        participants: [
          { id: "dina", name: "Dina Tarek", initials: "DT", is_you: false },
          { id: "me", name: "Kendra Avery", initials: "KA", is_you: true },
          { id: "serina", name: "Serina Zou", initials: "SZ", is_you: false },
        ],
        invited_count: 6,
      });
    });

    expect(screen.getByText("Waiting (3 of 6)")).toBeInTheDocument();
    expect(screen.getByText("You · Dina Tarek · Serina Zou")).toBeInTheDocument();
  });

  it("enters the meeting when the previous meeting becomes null", async () => {
    renderWaiting();
    await waitFor(() => expect(FakeSocket.instances.length).toBe(1));

    act(() => {
      FakeSocket.instances[0].open();
      FakeSocket.instances[0].receive({
        event: "waiting_room.updated",
        ...waitingPayload,
        current_meeting: null,
        estimated_wait_minutes: 0,
      });
    });

    await waitFor(() => expect(push).toHaveBeenCalledWith(BASE));
  });

  it("deletes waiting presence when leaving", async () => {
    renderWaiting();
    await waitFor(() => expect(api.joinWaitingRoom).toHaveBeenCalled());

    act(() => {
      screen.getByRole("button", { name: "Leave waiting room" }).click();
    });

    await waitFor(() => {
      expect(api.leaveWaitingRoom).toHaveBeenCalledWith("42", "2026-12-04T11:00:00+00:00");
      expect(push).toHaveBeenCalledWith("/meetings");
    });
  });
});
