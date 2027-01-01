import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn() }));

type FakeParticipant = {
  identity: string;
  name?: string;
  isMicrophoneEnabled: boolean;
  joinedAt?: Date;
};
type FakeTrack = { participant: FakeParticipant; source: string; publication: { isMuted: boolean } };
type RoomProps = {
  serverUrl: string;
  token: string;
  audio: boolean;
  video: boolean;
  options: Record<string, unknown>;
  onDisconnected: (reason?: number) => void;
  onError: (error: Error) => void;
  onMediaDeviceFailure: (failure?: string, kind?: string) => void;
  children: ReactNode;
};

/** What the mocked LiveKit hooks report. */
const call = vi.hoisted(() => ({
  props: null as unknown,
  state: {
    connection: "connected",
    remotes: [] as unknown[],
    tracks: [] as unknown[],
    speaking: [] as unknown[],
    microphone: true,
    camera: true,
    sharing: false,
    canPlayAudio: true,
  },
  local: {
    identity: "me",
    name: "Kendra Avery",
    isMicrophoneEnabled: true,
    joinedAt: new Date(0),
    setMicrophoneEnabled: vi.fn(),
    setCameraEnabled: vi.fn(),
    setScreenShareEnabled: vi.fn(),
  },
  room: { disconnect: vi.fn(), switchActiveDevice: vi.fn() },
  startAudio: vi.fn(),
}));

vi.mock("@/lib/axios", () => ({ apiClient: http, getApiBaseUrl: () => "http://api.test" }));
vi.mock("livekit-client", () => ({
  ConnectionError: class ConnectionError extends Error {
    constructor(public reason: number) {
      super("connection");
    }
  },
  ConnectionErrorReason: { ServerUnreachable: 1, Cancelled: 3 },
  ConnectionState: {
    Connecting: "connecting",
    Connected: "connected",
    Reconnecting: "reconnecting",
    SignalReconnecting: "signalReconnecting",
  },
  DisconnectReason: {
    CLIENT_INITIATED: 1,
    DUPLICATE_IDENTITY: 2,
    PARTICIPANT_REMOVED: 4,
    ROOM_DELETED: 5,
    ROOM_CLOSED: 10,
  },
  Track: { Source: { Camera: "camera", ScreenShare: "screen_share" } },
}));
vi.mock("@livekit/components-react", () => ({
  LiveKitRoom: (props: RoomProps) => {
    call.props = props;
    return <div data-testid="livekit-room">{props.children}</div>;
  },
  RoomAudioRenderer: () => <div data-testid="room-audio" />,
  VideoTrack: ({ trackRef }: { trackRef: FakeTrack }) => (
    <video data-testid={`${trackRef.source}-${trackRef.participant.identity}`} />
  ),
  useAudioPlayback: () => ({ canPlayAudio: call.state.canPlayAudio, startAudio: call.startAudio }),
  useConnectionState: () => call.state.connection,
  useLocalParticipant: () => ({
    localParticipant: call.local,
    isMicrophoneEnabled: call.state.microphone,
    isCameraEnabled: call.state.camera,
    isScreenShareEnabled: call.state.sharing,
  }),
  useParticipants: () => [call.local, ...call.state.remotes],
  useRoomContext: () => call.room,
  useSpeakingParticipants: () => call.state.speaking,
  useTracks: () => call.state.tracks,
}));
vi.mock("next/navigation", () => ({
  useRouter: vi.fn(),
  usePathname: vi.fn(),
  useSearchParams: vi.fn(),
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));

import { ConnectionError } from "livekit-client";

import {
  answer,
  apiError,
  CREDENTIALS,
  meetingResponses,
  mockNavigation,
  renderMeeting,
} from "@/test/meetings";
import { MeetingRoom } from "./MeetingRoom";

const person = (identity: string, name?: string, extra: Partial<FakeParticipant> = {}): FakeParticipant => ({
  identity,
  name,
  isMicrophoneEnabled: true,
  ...extra,
});
const track = (participant: unknown, source = "camera", isMuted = false) => ({
  participant,
  source,
  publication: { isMuted },
});

let responses: Record<string, unknown>;
const roomProps = () => call.props as RoomProps;
const tokenRequests = () => http.post.mock.calls.filter(([url]) => url === "/api/livekit/token/");
const stage = () => screen.getByRole("region", { name: "Meeting stage" });
const strip = () => screen.getByRole("group", { name: "Participants" });

function openRoom() {
  const navigation = mockNavigation("/meetings/42");
  const view = renderMeeting(<MeetingRoom meetingId="42" />);
  return { ...navigation, update: () => view.show(<MeetingRoom meetingId="42" />) };
}

async function joinCall() {
  const opened = openRoom();
  const join = await screen.findByRole("button", { name: "Join Now" });
  await waitFor(() => expect(join).toBeEnabled());
  fireEvent.click(join);
  await screen.findByTestId("livekit-room");
  return opened;
}

beforeEach(() => {
  responses = meetingResponses();
  for (const method of Object.values(http)) {
    method.mockReset().mockImplementation((url: string) => answer(responses, url));
  }
  call.props = null;
  Object.assign(call.state, {
    connection: "connected",
    remotes: [person("dina", "livekit-dina")],
    tracks: [],
    speaking: [],
    microphone: true,
    camera: true,
    sharing: false,
    canPlayAudio: true,
  });
  call.local.joinedAt = new Date();
  for (const fn of [
    call.local.setMicrophoneEnabled,
    call.local.setCameraEnabled,
    call.local.setScreenShareEnabled,
    call.room.disconnect,
    call.startAudio,
  ]) {
    fn.mockReset().mockResolvedValue(undefined);
  }
  call.room.switchActiveDevice.mockReset().mockResolvedValue(true);
});

describe("Joining", () => {
  it("fetches the token only on Join Now, then connects with the saved devices", async () => {
    openRoom();
    const join = await screen.findByRole("button", { name: "Join Now" });
    await waitFor(() => expect(join).toBeEnabled());
    expect(tokenRequests()).toHaveLength(0);

    fireEvent.click(join);
    await screen.findByTestId("livekit-room");

    expect(tokenRequests()).toHaveLength(1);
    expect(roomProps()).toMatchObject({
      serverUrl: CREDENTIALS.url,
      token: CREDENTIALS.token,
      audio: true,
      video: true,
      options: {
        audioCaptureDefaults: { deviceId: "mic-usb" },
        videoCaptureDefaults: { deviceId: "cam-usb" },
        audioOutput: { deviceId: "spk-usb" },
      },
    });
    expect(screen.getByTestId("room-audio")).toBeInTheDocument();
  });

  it("honours mute and video-off on join", async () => {
    responses["/api/meetings/preferences/"] = {
      ...(responses["/api/meetings/preferences/"] as object),
      mute_microphone_on_join: true,
      turn_off_video_on_join: true,
    };
    await joinCall();
    expect(roomProps()).toMatchObject({ audio: false, video: false });
  });

  it.each([
    [404, "You're not invited to this meeting"],
    [503, "Calls are unavailable right now"],
  ])("shows a message when the token request answers %i", async (status, message) => {
    responses["/api/livekit/token/"] = apiError(status);
    openRoom();
    const join = await screen.findByRole("button", { name: "Join Now" });
    await waitFor(() => expect(join).toBeEnabled());
    fireEvent.click(join);
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(screen.queryByTestId("livekit-room")).not.toBeInTheDocument();
  });

  it("shows not-found when the meeting is missing or private", async () => {
    responses["/api/meetings/42/"] = apiError(404);
    const quiet = vi.spyOn(console, "error").mockImplementation(() => {});
    const onError = vi.fn((event: ErrorEvent) => event.preventDefault());
    window.addEventListener("error", onError);
    try {
      mockNavigation("/meetings/42");
      const { Component } = await import("react");
      class Boundary extends Component<{ children: ReactNode }, { message: string }> {
        state = { message: "" };
        static getDerivedStateFromError(error: Error) {
          return { message: error.message };
        }
        render() {
          return this.state.message || this.props.children;
        }
      }
      renderMeeting(
        <Boundary>
          <MeetingRoom meetingId="42" />
        </Boundary>
      );
      expect(await screen.findByText("NEXT_NOT_FOUND")).toBeInTheDocument();
    } finally {
      window.removeEventListener("error", onError);
      quiet.mockRestore();
    }
  });

  it("sends a signed-out visitor to sign in", async () => {
    responses["/api/meetings/42/"] = apiError(401);
    const { replace } = openRoom();
    await waitFor(() => expect(replace).toHaveBeenCalledWith(expect.stringMatching(/^\/signin\?redirect=/)));
  });
});

describe("People in the call", () => {
  it("shows the waiting view while alone", async () => {
    call.state.remotes = [];
    await joinCall();
    expect(screen.getByText("Waiting for participants to join")).toBeInTheDocument();
    expect(within(strip()).getByRole("group", { name: "Kendra Avery (You)" })).toBeInTheDocument();
    expect(within(strip()).getAllByLabelText("Waiting participant")).toHaveLength(2);
  });

  it("names people from the invitee list, then LiveKit, and never by email", async () => {
    call.state.remotes = [
      person("dina", "wrong@example.com"),
      person("team-member", "Serina Zou"),
      person("nameless", "secret.person@example.com"),
    ];
    await joinCall();

    expect(within(stage()).getByText("Dina Tarek")).toBeInTheDocument();
    expect(within(strip()).getByRole("group", { name: "Serina Zou" })).toBeInTheDocument();
    expect(within(strip()).getByRole("group", { name: "FloBrain user" })).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("@");
  });

  it("puts the active speaker on the large tile and keeps them there in silence", async () => {
    const host = person("host");
    call.state.remotes = [person("dina"), host];
    call.state.tracks = [track(host)];
    const { update } = await joinCall();
    expect(within(stage()).getByRole("group", { name: "Dina Tarek" })).toBeInTheDocument();

    call.state.speaking = [host];
    update();
    expect(within(stage()).getByRole("group", { name: "Mohamed A." })).toBeInTheDocument();
    expect(within(stage()).getByTestId("camera-host")).toBeInTheDocument();
    expect(within(strip()).getByRole("group", { name: "Dina Tarek" })).toBeInTheDocument();

    call.state.speaking = [];
    update();
    expect(within(stage()).getByRole("group", { name: "Mohamed A." })).toBeInTheDocument();
  });

  it("shows initials for a camera that is off and an icon for a muted microphone", async () => {
    const dina = person("dina", undefined, { isMicrophoneEnabled: false });
    call.state.remotes = [dina];
    call.state.tracks = [track(dina, "camera", true)];
    await joinCall();
    expect(within(stage()).getByText("DT")).toBeInTheDocument();
    expect(within(stage()).getByLabelText("Muted")).toBeInTheDocument();
    expect(screen.queryByTestId("camera-dina")).not.toBeInTheDocument();
  });

  it("makes a shared screen the large tile", async () => {
    const dina = person("dina");
    call.state.remotes = [dina];
    call.state.tracks = [track(dina), track(dina, "screen_share")];
    await joinCall();
    expect(within(stage()).getByRole("group", { name: "Dina Tarek's screen" })).toBeInTheDocument();
    expect(within(stage()).getByTestId("screen_share-dina")).toBeInTheDocument();
    expect(within(strip()).getByTestId("camera-dina")).toBeInTheDocument();
  });

  it("counts from the earliest join time, even after that person leaves", async () => {
    const now = Date.now();
    call.local.joinedAt = new Date(now - 60_000);
    call.state.remotes = [person("dina", undefined, { joinedAt: new Date(now - 3_600_000) })];
    const { update } = await joinCall();
    expect(screen.getByRole("timer")).toHaveTextContent(/^01:00:0\d$/);

    call.state.remotes = [person("host", undefined, { joinedAt: new Date(now) })];
    update();
    expect(screen.getByRole("timer")).toHaveTextContent(/^01:00:0\d$/);
  });
});

describe("Controls", () => {
  it("toggles the microphone, camera and screen share, and announces mute", async () => {
    const { update } = await joinCall();

    fireEvent.click(screen.getByRole("button", { name: "Mute microphone" }));
    expect(call.local.setMicrophoneEnabled).toHaveBeenCalledWith(false);
    fireEvent.click(screen.getByRole("button", { name: "Turn off camera" }));
    expect(call.local.setCameraEnabled).toHaveBeenCalledWith(false);
    fireEvent.click(screen.getByRole("button", { name: "Share screen" }));
    expect(call.local.setScreenShareEnabled).toHaveBeenCalledWith(true);

    call.state.microphone = false;
    call.state.sharing = true;
    update();
    expect(screen.getByText("Microphone muted")).toHaveAttribute("aria-live", "polite");
    fireEvent.click(screen.getByRole("button", { name: "Unmute microphone" }));
    expect(call.local.setMicrophoneEnabled).toHaveBeenLastCalledWith(true);
    fireEvent.click(screen.getByRole("button", { name: "Stop sharing screen" }));
    expect(call.local.setScreenShareEnabled).toHaveBeenLastCalledWith(false);
    expect(screen.queryByRole("button", { name: /record/i })).not.toBeInTheDocument();
  });

  it("disconnects and returns to the meetings page on Leave", async () => {
    const { push } = await joinCall();
    fireEvent.click(screen.getByRole("button", { name: "Leave" }));
    expect(call.room.disconnect).toHaveBeenCalledTimes(1);
    expect(push).toHaveBeenCalledWith("/meetings");
  });

  it("switches a device during the call and saves it; a failure is not saved", async () => {
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        enumerateDevices: vi.fn().mockResolvedValue([
          { kind: "audioinput", deviceId: "mic-air", label: "AirPods" },
          { kind: "videoinput", deviceId: "cam-2", label: "Studio Camera" },
        ]),
      },
    });
    await joinCall();
    fireEvent.click(screen.getByRole("button", { name: "Device settings" }));
    await screen.findByRole("option", { name: "AirPods" });

    fireEvent.change(screen.getByRole("combobox", { name: "Microphone" }), { target: { value: "mic-air" } });
    expect(call.room.switchActiveDevice).toHaveBeenCalledWith("audioinput", "mic-air", true);
    await waitFor(() =>
      expect(http.put).toHaveBeenCalledWith(
        "/api/meetings/preferences/",
        expect.objectContaining({ microphone_id: "mic-air", camera_id: "cam-usb" })
      )
    );

    call.room.switchActiveDevice.mockRejectedValueOnce(new Error("gone"));
    fireEvent.change(screen.getByRole("combobox", { name: "Camera" }), { target: { value: "cam-2" } });
    expect(await screen.findByText(/couldn't switch to that camera/)).toBeInTheDocument();
    expect(http.put).toHaveBeenCalledTimes(1);
  });
});

describe("Problems during the call", () => {
  it("explains a blocked microphone and a missing camera", async () => {
    call.state.microphone = false;
    call.state.camera = false;
    await joinCall();
    act(() => {
      roomProps().onMediaDeviceFailure("PermissionDenied", "audioinput");
      roomProps().onMediaDeviceFailure("NotFound", "videoinput");
    });
    expect(screen.getByText(/Your browser is blocking the microphone/)).toBeInTheDocument();
    expect(screen.getByText(/No camera found/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Turn on camera" })).toBeInTheDocument();
    expect(screen.getByTestId("livekit-room")).toBeInTheDocument();
  });

  it("shows Reconnecting, then a Rejoin that gets a new token and stays muted", async () => {
    const { update } = await joinCall();
    fireEvent.click(screen.getByRole("button", { name: "Mute microphone" }));
    call.state.connection = "reconnecting";
    update();
    expect(screen.getByText("Reconnecting…")).toBeInTheDocument();

    act(() => roomProps().onDisconnected(undefined));
    expect(screen.getByText("The connection to the call was lost.")).toBeInTheDocument();
    call.state.connection = "connected";
    fireEvent.click(screen.getByRole("button", { name: "Rejoin" }));
    await screen.findByTestId("livekit-room");
    expect(tokenRequests()).toHaveLength(2);
    expect(roomProps()).toMatchObject({ audio: false, video: true });
  });

  it("offers Rejoin when the first connection fails, but not after the user left", async () => {
    const FakeError = ConnectionError as unknown as new (reason: number) => Error;
    await joinCall();
    act(() => roomProps().onError(new FakeError(3)));
    expect(screen.getByTestId("livekit-room")).toBeInTheDocument();
    act(() => roomProps().onError(new FakeError(1)));
    expect(screen.getByRole("button", { name: "Rejoin" })).toBeInTheDocument();
  });

  it("says when another tab took over the call", async () => {
    await joinCall();
    act(() => roomProps().onDisconnected(2));
    expect(screen.getByText(/joined this call from another tab/)).toBeInTheDocument();
  });

  it("offers to turn on sound the browser paused", async () => {
    call.state.canPlayAudio = false;
    await joinCall();
    fireEvent.click(screen.getByRole("button", { name: "Turn on sound" }));
    expect(call.startAudio).toHaveBeenCalled();
  });
});
