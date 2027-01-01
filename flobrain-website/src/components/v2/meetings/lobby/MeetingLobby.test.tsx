import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }));
const livekit = vi.hoisted(() => ({
  createLocalVideoTrack: vi.fn(),
  createLocalAudioTrack: vi.fn(),
  createAudioAnalyser: vi.fn(),
}));
const playTestTone = vi.hoisted(() => vi.fn());

vi.mock("@/lib/axios", () => ({ apiClient: http, getApiBaseUrl: () => "http://api.test" }));
vi.mock("@/contexts/AuthContext", () => ({ getAccessToken: () => null }));
vi.mock("livekit-client", () => livekit);
vi.mock("../mediaDevices", async (original) => ({
  ...(await original<typeof import("../mediaDevices")>()),
  playTestTone,
}));
vi.mock("next/navigation", () => ({
  useRouter: vi.fn(),
  usePathname: vi.fn(),
  useSearchParams: vi.fn(),
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));

import {
  answer,
  apiError,
  AT,
  AT_QUERY,
  CREDENTIALS,
  meetingResponses,
  mockNavigation,
  renderMeeting,
  WAITING_BUSY,
} from "@/test/meetings";
import { useCallSession } from "../CallSessionProvider";
import { JoinPreview } from "./JoinPreview";
import { MeetingLobbyLayout } from "./MeetingLobbyLayout";
import { MeetingLobbyLoader } from "./MeetingLobbyLoader";
import { WaitingRoom } from "./WaitingRoom";

const device = (kind: MediaDeviceInfo["kind"], deviceId: string, label: string) => ({ kind, deviceId, label });

let responses: Record<string, unknown>;
let order: string[];
let camera: { stop: () => void; attach: () => void; detach: () => void };
let microphone: { stop: () => void };

/** Records when the call session starts, as the room page would see it. */
function SessionProbe() {
  const { session } = useCallSession();
  if (session && !order.includes("session")) order.push("session");
  return <output data-testid="session">{session?.credentials.room ?? "none"}</output>;
}

function lobby(screenName: "join" | "waiting") {
  return (
    <>
      <MeetingLobbyLoader meetingId="42">
        <MeetingLobbyLayout>{screenName === "join" ? <JoinPreview /> : <WaitingRoom />}</MeetingLobbyLayout>
      </MeetingLobbyLoader>
      <SessionProbe />
    </>
  );
}

async function openJoin() {
  const navigation = mockNavigation("/meetings/42/join");
  const view = renderMeeting(lobby("join"));
  await screen.findByRole("region", { name: "Camera preview" });
  return { ...navigation, ...view };
}

const tokenRequests = () => http.post.mock.calls.filter(([url]) => url === "/api/livekit/token/");

beforeEach(() => {
  localStorage.clear();
  responses = meetingResponses();
  order = [];
  for (const method of Object.values(http)) {
    method.mockReset().mockImplementation((url: string) => answer(responses, url));
  }
  camera = {
    stop: vi.fn(() => void order.push("camera stopped")),
    attach: vi.fn(),
    detach: vi.fn(),
  };
  microphone = { stop: vi.fn(() => void order.push("microphone stopped")) };
  livekit.createLocalVideoTrack.mockReset().mockResolvedValue(camera);
  livekit.createLocalAudioTrack.mockReset().mockResolvedValue(microphone);
  livekit.createAudioAnalyser
    .mockReset()
    .mockReturnValue({ calculateVolume: () => 0.5, cleanup: vi.fn().mockResolvedValue(undefined) });
  playTestTone.mockReset().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: {
      enumerateDevices: vi.fn().mockResolvedValue([
        device("audioinput", "default", "Default - Built-in"),
        device("audioinput", "mic-usb", "USB Microphone"),
        device("audioinput", "mic-air", "AirPods"),
        device("audiooutput", "spk-usb", "USB Speakers"),
        device("videoinput", "cam-usb", "USB Camera"),
      ]),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    },
  });
});

describe("Join page", () => {
  it("shows the meeting, sidebar and controls from the API, without a Record button", async () => {
    await openJoin();

    expect(http.get).toHaveBeenCalledWith("/api/meetings/42/", { params: { at: AT } });
    const panel = screen.getByRole("region", { name: "UX/UI Design Meeting" });
    expect(within(panel).getByText("Host: Mohamed A.")).toBeInTheDocument();
    expect(await screen.findByText("Kendra Avery (You)")).toBeInTheDocument();
    expect(await screen.findByText("Multi-Modal Perception")).toBeInTheDocument();
    expect(screen.getByText("Weekly")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View all 20 events" })).toBeInTheDocument();
    expect(await screen.findByText(/48:13/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /record/i })).not.toBeInTheDocument();
  });

  it("previews the saved camera and microphone and shows the level", async () => {
    await openJoin();

    expect(await screen.findByLabelText("Your camera")).toBeInTheDocument();
    expect(livekit.createLocalVideoTrack).toHaveBeenCalledWith({ deviceId: "cam-usb" });
    expect(livekit.createLocalAudioTrack).toHaveBeenCalledWith({ deviceId: "mic-usb" });
    expect(camera.attach).toHaveBeenCalled();
    await waitFor(() =>
      expect(screen.getByRole("meter", { name: "Microphone level" })).toHaveAttribute("aria-valuenow", "10")
    );
  });

  it("lists the browser's devices and saves a change with the other settings", async () => {
    await openJoin();
    await screen.findByRole("option", { name: "AirPods" });

    const select = screen.getByRole("combobox", { name: "Microphone" });
    expect(select).toHaveValue("mic-usb");
    expect(within(select).getAllByRole("option").map((option) => option.textContent)).toEqual([
      "System default",
      "USB Microphone",
      "AirPods",
    ]);

    fireEvent.change(select, { target: { value: "mic-air" } });

    await waitFor(() =>
      expect(http.put).toHaveBeenCalledWith("/api/meetings/preferences/", {
        microphone_id: "mic-air",
        speaker_id: "spk-usb",
        camera_id: "cam-usb",
        mute_microphone_on_join: false,
        turn_off_video_on_join: false,
      })
    );
    await waitFor(() =>
      expect(livekit.createLocalAudioTrack).toHaveBeenLastCalledWith({ deviceId: "mic-air" })
    );
    expect(microphone.stop).toHaveBeenCalledTimes(1);
  });

  it("turns the camera off from the bottom bar and shows initials", async () => {
    await openJoin();
    await screen.findByLabelText("Your camera");

    fireEvent.click(screen.getByRole("button", { name: "Turn off camera" }));

    expect(screen.getByRole("switch", { name: "Turn off my video when I join" })).toHaveAttribute("aria-checked", "true");
    expect(camera.stop).toHaveBeenCalled();
    expect(screen.queryByLabelText("Your camera")).not.toBeInTheDocument();
    expect(screen.getByTestId("preview-initials")).toHaveTextContent("KA");
  });

  it("tests the chosen speaker", async () => {
    await openJoin();
    await screen.findByRole("option", { name: "USB Speakers" });
    fireEvent.click(screen.getByRole("button", { name: "Test" }));
    expect(playTestTone).toHaveBeenCalledWith("spk-usb");
    expect(await screen.findByRole("button", { name: "Test" })).toBeEnabled();
  });

  it.each([
    ["NotAllowedError", /Your browser is blocking the camera/],
    ["NotFoundError", /No camera found/],
  ])("explains a %s and still lets the user join", async (name, message) => {
    livekit.createLocalVideoTrack.mockRejectedValue(Object.assign(new Error("x"), { name }));
    const { push } = await openJoin();

    expect(await screen.findByText(message)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Join Meeting" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith(`/meetings/42${AT_QUERY}`));
  });
});

describe("Entering the room", () => {
  it("fetches the token only on click, and stops the preview before the call starts", async () => {
    const log = vi.spyOn(console, "log");
    const { push } = await openJoin();
    await screen.findByLabelText("Your camera");
    expect(tokenRequests()).toHaveLength(0);

    fireEvent.click(screen.getByRole("button", { name: "Join Meeting" }));

    await waitFor(() => expect(screen.getByTestId("session")).toHaveTextContent(CREDENTIALS.room));
    expect(tokenRequests()).toEqual([["/api/livekit/token/", { calendar_event_id: 42 }]]);
    expect(order.indexOf("session")).toBeGreaterThan(order.indexOf("camera stopped"));
    expect(order.indexOf("session")).toBeGreaterThan(order.indexOf("microphone stopped"));
    expect(order).toContain("camera stopped");

    // The address keeps the session of a repeating meeting, and never the token.
    expect(push).toHaveBeenCalledWith(`/meetings/42${AT_QUERY}`);
    expect(JSON.stringify(push.mock.calls)).not.toContain(CREDENTIALS.token);
    expect(JSON.stringify({ ...localStorage, ...sessionStorage })).not.toContain(CREDENTIALS.token);
    expect(JSON.stringify(log.mock.calls)).not.toContain(CREDENTIALS.token);
  });

  it.each([
    [404, "You're not invited to this meeting"],
    [503, "Calls are unavailable right now"],
  ])("shows a message when the token request answers %i", async (status, message) => {
    responses["/api/livekit/token/"] = apiError(status);
    const { push } = await openJoin();
    await screen.findByLabelText("Your camera");

    fireEvent.click(screen.getByRole("button", { name: "Join Meeting" }));

    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
    expect(camera.stop).not.toHaveBeenCalled();
  });

  it("sends the user to sign in on 401", async () => {
    responses["/api/livekit/token/"] = apiError(401);
    const { push } = await openJoin();
    fireEvent.click(screen.getByRole("button", { name: "Join Meeting" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith(expect.stringMatching(/^\/signin\?redirect=/)));
  });

  it("goes to the waiting room without a token while another meeting runs", async () => {
    responses["/api/meetings/42/waiting-room/"] = WAITING_BUSY;
    const { push } = await openJoin();
    fireEvent.click(screen.getByRole("button", { name: "Join Meeting" }));
    expect(push).toHaveBeenCalledWith(`/meetings/42/waiting${AT_QUERY}`);
    expect(tokenRequests()).toHaveLength(0);
  });
});

describe("Waiting room screen", () => {
  it("shows the room status and links back to the device test", async () => {
    responses["/api/meetings/42/waiting-room/"] = WAITING_BUSY;
    mockNavigation("/meetings/42/waiting");
    renderMeeting(lobby("waiting"));

    expect(
      await screen.findByRole("heading", { name: "The previous meeting is still in progress" })
    ).toBeInTheDocument();
    const status = screen.getByRole("region", { name: "Room status" });
    expect(within(status).getByText("6 min over")).toBeInTheDocument();
    expect(within(status).getByText("Estimated wait: ~5 min")).toBeInTheDocument();
    expect(within(status).getByText("Waiting (2 of 5)")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Test mic & camera" })).toHaveAttribute("href", `/meetings/42/join${AT_QUERY}`);
  });

  it("keeps device choices when moving between the two screens", async () => {
    const { show } = await openJoin();
    fireEvent.click(screen.getByRole("switch", { name: "Turn off my video when I join" }));

    mockNavigation("/meetings/42/waiting");
    await act(async () => show(lobby("waiting")));
    expect(screen.getByRole("button", { name: "Turn on camera" })).toBeInTheDocument();
  });
});
