import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { usePathname, useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SPEAKER_TEST_MS } from "./DeviceSettingsPanel";
import { JoinPreview } from "./JoinPreview";
import { getMockMeetingLobby, MOCK_MEETING_LOBBY } from "./lobbyMockData";
import type { MeetingLobbyData } from "./lobbyTypes";
import { MeetingLobbyLayout } from "./MeetingLobbyLayout";
import { MeetingLobbyProvider } from "./MeetingLobbyProvider";
import { WaitingRoom } from "./WaitingRoom";

const BASE = "/meetings/ux-ui-design-weekly";
const push = vi.fn();

function Lobby({ lobby = MOCK_MEETING_LOBBY, children }: { lobby?: MeetingLobbyData; children: ReactNode }) {
  return (
    <MeetingLobbyProvider lobby={lobby}>
      <MeetingLobbyLayout>{children}</MeetingLobbyLayout>
    </MeetingLobbyProvider>
  );
}

function renderJoin(lobby?: MeetingLobbyData) {
  vi.mocked(usePathname).mockReturnValue(`${BASE}/join`);
  return render(
    <Lobby lobby={lobby}>
      <JoinPreview />
    </Lobby>
  );
}

function renderWaiting(lobby?: MeetingLobbyData) {
  vi.mocked(usePathname).mockReturnValue(`${BASE}/waiting`);
  return render(
    <Lobby lobby={lobby}>
      <WaitingRoom />
    </Lobby>
  );
}

beforeEach(() => {
  push.mockReset();
  vi.mocked(useRouter).mockReturnValue({
    push,
    replace: vi.fn(),
    back: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
    prefetch: vi.fn(),
    bfcacheId: "test",
  });
});

afterEach(() => {
  vi.useRealTimers();
});

describe("Meeting join layout", () => {
  it("shows the heading, meeting time, sidebar and bottom bar", () => {
    renderJoin();

    expect(
      screen.getByRole("heading", { level: 1, name: "Check your camera and mic" })
    ).toBeInTheDocument();
    expect(screen.getByText("Fri, Dec 4, 2026 | 11:00 AM")).toBeInTheDocument();

    const sidebar = screen.getByRole("complementary", { name: "Meetings sidebar" });
    expect(within(sidebar).getByText("Multi-Modal Perception")).toBeInTheDocument();
    expect(within(sidebar).getByRole("link", { name: "View all 20 events" })).toHaveAttribute(
      "href",
      "/meetings"
    );
    expect(
      within(sidebar).getByRole("link", { name: "Play Front End Weekly recording" })
    ).toHaveAttribute("href", "/meetings/recordings");
    expect(within(sidebar).getByText("Thu, Dec 3")).toBeInTheDocument();
    expect(within(sidebar).getByRole("link", { name: "Back to meetings" })).toHaveAttribute(
      "href",
      "/meetings"
    );

    const controls = screen.getByRole("contentinfo", { name: "Meeting controls" });
    for (const name of ["Mute microphone", "Turn off camera", "Share screen", "Record meeting", "Toggle chat", "More options", "Cancel", "Join Meeting"]) {
      expect(within(controls).getByRole("button", { name })).toBeInTheDocument();
    }
    expect(within(controls).queryByRole("button", { name: "Leave" })).not.toBeInTheDocument();
  });

  it("goes to the waiting room on Join while the previous meeting runs, and home on Cancel", () => {
    renderJoin();

    fireEvent.click(screen.getByRole("button", { name: "Join Meeting" }));
    expect(push).toHaveBeenLastCalledWith(`${BASE}/waiting`);

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(push).toHaveBeenLastCalledWith("/meetings");
  });

  it("joins straight away when the room is free", () => {
    renderJoin({
      ...MOCK_MEETING_LOBBY,
      waitingRoom: { ...MOCK_MEETING_LOBBY.waitingRoom, currentMeeting: null },
    });

    fireEvent.click(screen.getByRole("button", { name: "Join Meeting" }));
    expect(push).toHaveBeenLastCalledWith(BASE);
  });
});

describe("Join Preview", () => {
  it("shows the camera preview and the meeting details", () => {
    renderJoin();

    const preview = screen.getByRole("region", { name: "Camera preview" });
    expect(within(preview).getByText("Camera preview")).toBeInTheDocument();
    expect(within(preview).getByText("Kendra Avery (You)")).toBeInTheDocument();
    expect(
      within(preview).getByText("If the host hasn't started the meeting, please wait in this room.")
    ).toBeInTheDocument();

    const panel = screen.getByRole("region", { name: "UX/UI Design Meeting" });
    expect(within(panel).getByText("Fri, Dec 4, 2026 · 11:00 AM")).toBeInTheDocument();
    expect(within(panel).getByText("Host: Mohamed A.")).toBeInTheDocument();
    expect(within(panel).getByRole("combobox", { name: "Microphone" })).toHaveValue("mic-default");
    expect(within(panel).getByRole("combobox", { name: "Speaker" })).toHaveValue("spk-default");
    expect(within(panel).getByRole("combobox", { name: "Camera" })).toHaveValue("cam-facetime");
    expect(within(panel).getByRole("meter", { name: "Microphone level" })).toBeInTheDocument();
  });

  it("selects mock devices", () => {
    renderJoin();

    const microphone = screen.getByRole("combobox", { name: "Microphone" });
    fireEvent.change(microphone, { target: { value: "mic-airpods" } });
    expect(microphone).toHaveValue("mic-airpods");

    const camera = screen.getByRole("combobox", { name: "Camera" });
    expect(within(camera).getAllByRole("option").map((o) => o.textContent)).toEqual([
      "FaceTime HD Camera",
      "Studio Display Camera",
    ]);
    fireEvent.change(camera, { target: { value: "cam-display" } });
    expect(camera).toHaveValue("cam-display");
  });

  it("keeps the join toggles and the bottom mic and camera buttons in sync", () => {
    renderJoin();

    const muteSwitch = screen.getByRole("switch", { name: "Mute my microphone when I join" });
    const videoSwitch = screen.getByRole("switch", { name: "Turn off my video when I join" });
    expect(muteSwitch).toHaveAttribute("aria-checked", "false");

    fireEvent.click(muteSwitch);
    expect(muteSwitch).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("button", { name: "Unmute microphone" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(screen.getByRole("meter", { name: "Microphone level" })).toHaveAttribute(
      "aria-valuenow",
      "0"
    );
    expect(screen.getByText("Your microphone is muted")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Turn off camera" }));
    expect(videoSwitch).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("Camera off")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Unmute microphone" }));
    expect(muteSwitch).toHaveAttribute("aria-checked", "false");
  });

  it("simulates a speaker test", () => {
    vi.useFakeTimers();
    renderJoin();

    const test = screen.getByRole("button", { name: "Test" });
    fireEvent.click(test);
    expect(test).toHaveTextContent("Playing…");
    expect(test).toHaveAttribute("aria-pressed", "true");
    expect(
      screen.getByText("Playing a test sound on Default - MacBook Pro Speakers")
    ).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(SPEAKER_TEST_MS);
    });
    expect(test).toHaveTextContent("Test");
    expect(test).toHaveAttribute("aria-pressed", "false");
  });
});

describe("Meeting Still in Progress", () => {
  it("explains the wait and shows the room status", () => {
    renderWaiting();

    expect(
      screen.getByRole("heading", { level: 2, name: "The previous meeting is still in progress" })
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "You're in the waiting room. The host, Mohamed A., will let you in as soon as Multi-Modal Perception wraps up."
      )
    ).toBeInTheDocument();

    const status = screen.getByRole("region", { name: "Room status" });
    expect(within(status).getByText("Now in this room")).toBeInTheDocument();
    expect(
      within(status).getByText("Started 10:30 AM · Scheduled to end 11:00 AM")
    ).toBeInTheDocument();
    expect(within(status).getByText("6 min over")).toBeInTheDocument();
    expect(
      within(status).getByRole("progressbar", { name: "Multi-Modal Perception progress" })
    ).toHaveAttribute("aria-valuenow", "100");
    expect(within(status).getByText("Scheduled for 11:00 AM")).toBeInTheDocument();
    expect(within(status).getByText("Estimated wait: ~5 min")).toBeInTheDocument();
    expect(within(status).getByText("Waiting (3 of 5)")).toBeInTheDocument();
    expect(within(status).getByText("You · Dina Tarek · Serina Zou")).toBeInTheDocument();
    expect(screen.getByText("You'll hear a sound when you're admitted.")).toBeInTheDocument();
  });

  it("shows time left instead of overtime while the previous meeting is on schedule", () => {
    renderWaiting({
      ...MOCK_MEETING_LOBBY,
      waitingRoom: { ...MOCK_MEETING_LOBBY.waitingRoom, now: "2026-12-04T10:50" },
    });

    expect(screen.getByText("10 min left")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "67");
  });

  it("says the room is ready when no meeting is running", () => {
    renderWaiting({
      ...MOCK_MEETING_LOBBY,
      waitingRoom: { ...MOCK_MEETING_LOBBY.waitingRoom, currentMeeting: null },
    });

    expect(screen.getByRole("heading", { level: 2, name: "The room is ready" })).toBeInTheDocument();
    expect(screen.queryByText("Now in this room")).not.toBeInTheDocument();
  });

  it("links back to the test screen and supports leaving or joining", () => {
    renderWaiting();

    expect(screen.getByRole("link", { name: "Test mic & camera" })).toHaveAttribute(
      "href",
      `${BASE}/join`
    );

    fireEvent.click(screen.getByRole("button", { name: "Leave waiting room" }));
    expect(push).toHaveBeenLastCalledWith("/meetings");

    push.mockReset();
    fireEvent.click(screen.getByRole("button", { name: "Join Meeting" }));
    expect(push).toHaveBeenLastCalledWith(BASE);
  });
});

describe("Device choices across screens", () => {
  it("keeps device choices when moving between Join Preview and the waiting room", () => {
    vi.mocked(usePathname).mockReturnValue(`${BASE}/join`);
    const { rerender } = render(
      <Lobby>
        <JoinPreview />
      </Lobby>
    );

    fireEvent.change(screen.getByRole("combobox", { name: "Speaker" }), {
      target: { value: "spk-airpods" },
    });
    fireEvent.click(screen.getByRole("switch", { name: "Turn off my video when I join" }));

    vi.mocked(usePathname).mockReturnValue(`${BASE}/waiting`);
    rerender(
      <Lobby>
        <WaitingRoom />
      </Lobby>
    );
    expect(screen.getByRole("button", { name: "Turn on camera" })).toBeInTheDocument();

    vi.mocked(usePathname).mockReturnValue(`${BASE}/join`);
    rerender(
      <Lobby>
        <JoinPreview />
      </Lobby>
    );
    expect(screen.getByRole("combobox", { name: "Speaker" })).toHaveValue("spk-airpods");
    expect(screen.getByRole("switch", { name: "Turn off my video when I join" })).toHaveAttribute(
      "aria-checked",
      "true"
    );
  });
});

describe("getMockMeetingLobby", () => {
  it("finds the mock meeting and rejects unknown ids", () => {
    expect(getMockMeetingLobby("ux-ui-design-weekly")).toBe(MOCK_MEETING_LOBBY);
    expect(getMockMeetingLobby("nope")).toBeUndefined();
  });
});
