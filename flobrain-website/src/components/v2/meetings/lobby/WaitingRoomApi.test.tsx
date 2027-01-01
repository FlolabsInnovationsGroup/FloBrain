import { act, screen, waitFor } from "@testing-library/react";
import type { Mock } from "vitest";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  fetchWaitingRoom: vi.fn(),
  joinWaitingRoom: vi.fn(),
  leaveWaitingRoom: vi.fn(),
}));
const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn() }));

vi.mock("@/contexts/AuthContext", () => ({ getAccessToken: () => "tok" }));
vi.mock("@/lib/axios", () => ({
  apiClient: http,
  getApiBaseUrl: () => "http://localhost:8000",
}));
vi.mock("@/lib/api/meetings", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/meetings")>();
  return { ...actual, ...api };
});

import {
  answer,
  AT,
  AT_QUERY,
  meetingResponses,
  mockNavigation,
  renderMeeting,
  WAITING_BUSY as waitingPayload,
} from "@/test/meetings";
import { MeetingLobbyLayout } from "./MeetingLobbyLayout";
import { MeetingLobbyLoader } from "./MeetingLobbyLoader";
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

let push: Mock;

beforeEach(() => {
  api.fetchWaitingRoom.mockReset().mockResolvedValue(waitingPayload);
  api.joinWaitingRoom.mockReset().mockResolvedValue(waitingPayload);
  api.leaveWaitingRoom.mockReset().mockResolvedValue(undefined);
  FakeSocket.instances = [];
  vi.stubGlobal("WebSocket", FakeSocket);

  const answers = (url: string) => answer(meetingResponses(), url);
  http.get.mockReset().mockImplementation(answers);
  http.post.mockReset().mockImplementation(answers);
  ({ push } = mockNavigation("/meetings/42/waiting"));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function renderWaiting() {
  return renderMeeting(
    <MeetingLobbyLoader meetingId="42">
      <MeetingLobbyLayout>
        <WaitingRoom />
      </MeetingLobbyLayout>
    </MeetingLobbyLoader>
  );
}

describe("Waiting room API integration", () => {
  it("loads the waiting list, joins and renders live updates", async () => {
    renderWaiting();

    await waitFor(() => {
      expect(screen.getByText("Waiting (2 of 5)")).toBeInTheDocument();
    });
    expect(screen.getByText("You · Dina Tarek")).toBeInTheDocument();
    expect(api.fetchWaitingRoom).toHaveBeenCalledWith("42", AT);
    expect(api.joinWaitingRoom).toHaveBeenCalledWith("42", AT);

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
    expect(http.post).not.toHaveBeenCalled();

    act(() => {
      FakeSocket.instances[0].open();
      FakeSocket.instances[0].receive({
        event: "waiting_room.updated",
        ...waitingPayload,
        current_meeting: null,
        estimated_wait_minutes: 0,
      });
    });

    await waitFor(() => expect(push).toHaveBeenCalledWith(`/meetings/42${AT_QUERY}`));
    expect(http.post).toHaveBeenCalledTimes(1);
    expect(http.post).toHaveBeenCalledWith("/api/livekit/token/", { calendar_event_id: 42 });
  });

  it("deletes waiting presence when leaving", async () => {
    renderWaiting();
    await waitFor(() => expect(api.joinWaitingRoom).toHaveBeenCalled());

    act(() => {
      screen.getByRole("button", { name: "Leave waiting room" }).click();
    });

    await waitFor(() => {
      expect(api.leaveWaitingRoom).toHaveBeenCalledWith("42", AT);
      expect(push).toHaveBeenCalledWith("/meetings");
    });
  });
});
