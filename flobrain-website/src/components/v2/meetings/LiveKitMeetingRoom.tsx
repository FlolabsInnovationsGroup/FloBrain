"use client";

import {
  LiveKitRoom,
  RoomAudioRenderer,
  VideoTrack,
  useAudioPlayback,
  useConnectionState,
  useLocalParticipant,
  useParticipants,
  useRoomContext,
  useSpeakingParticipants,
  useTracks,
  type TrackReference,
} from "@livekit/components-react";
import {
  ConnectionError,
  ConnectionErrorReason,
  ConnectionState,
  DisconnectReason,
  Track,
  type MediaDeviceFailure,
  type Participant,
  type RoomOptions,
} from "livekit-client";
import { useCallback, useMemo, useState } from "react";

import type { MeetingDetailApi } from "@/lib/api/meetings";
import type { CallNoticeItem } from "./CallNotice";
import { CallDeviceSettings } from "./CallDeviceSettings";
import type { CallSession } from "./CallSessionProvider";
import { CallTimer } from "./CallTimer";
import {
  mediaFailureFromError,
  mediaFailureMessage,
  type CallEndReason,
  type MediaDeviceName,
  type MediaFailure,
} from "./callMessages";
import type { DevicePreferences } from "./lobby/lobbyTypes";
import { MeetingControls } from "./MeetingControls";
import { STRIP_TILES, type ParticipantTile } from "./MeetingParticipantStrip";
import { MeetingsScreen } from "./MeetingsScreen";
import type { StageTile } from "./MeetingStage";
import type { MeetingRoomInfo } from "./meetingTypes";
import { meetingNames, nameInitials, participantName } from "./participantNames";

type DeviceFailures = Partial<Record<MediaDeviceName, MediaFailure | null>>;

type LiveKitMeetingRoomProps = {
  meeting: MeetingDetailApi;
  room: MeetingRoomInfo;
  session: CallSession;
  /** The user pressed Leave; the call is already disconnecting. */
  onLeave: () => void;
  /** The call stopped for any other reason. */
  onEnded: (reason: CallEndReason) => void;
  onSavePreferences: (changes: Partial<DevicePreferences>) => void;
  /** Mute and camera changes during the call, so a rejoin never switches them back on. */
  onRejoinChoices: (changes: Partial<DevicePreferences>) => void;
};

function roomOptions(preferences: DevicePreferences): RoomOptions {
  return {
    // Only download the size and the videos that are on screen.
    adaptiveStream: true,
    dynacast: true,
    audioCaptureDefaults: { deviceId: preferences.microphoneId || undefined },
    videoCaptureDefaults: { deviceId: preferences.cameraId || undefined },
    audioOutput: { deviceId: preferences.speakerId || undefined },
  };
}

/** Null when the user left on purpose. */
function endReason(reason: DisconnectReason | undefined): CallEndReason | null {
  switch (reason) {
    case DisconnectReason.CLIENT_INITIATED:
      return null;
    case DisconnectReason.DUPLICATE_IDENTITY:
      return "duplicate";
    case DisconnectReason.PARTICIPANT_REMOVED:
      return "removed";
    case DisconnectReason.ROOM_DELETED:
    case DisconnectReason.ROOM_CLOSED:
      return "ended";
    default:
      return "lost";
  }
}

/** The live call. Loaded with next/dynamic so LiveKit stays out of other pages. */
export function LiveKitMeetingRoom({
  meeting,
  room,
  session,
  onLeave,
  onEnded,
  onSavePreferences,
  onRejoinChoices,
}: LiveKitMeetingRoomProps) {
  // Fixed for the whole call: LiveKitRoom reconnects when its options change.
  const [{ credentials, preferences }] = useState(session);
  const options = useMemo(() => roomOptions(preferences), [preferences]);
  const [failures, setFailures] = useState<DeviceFailures>({});

  const handleDisconnected = useCallback(
    (reason?: DisconnectReason) => {
      const ended = endReason(reason);
      if (ended) onEnded(ended);
    },
    [onEnded]
  );

  // Also called when a device can't start, which onMediaDeviceFailure reports.
  const handleError = useCallback(
    (error: Error) => {
      // Cancelled means the user left while it was still connecting.
      if (
        error instanceof ConnectionError &&
        error.reason !== ConnectionErrorReason.Cancelled
      ) {
        onEnded("lost");
      }
    },
    [onEnded]
  );

  const reportFailure = useCallback((device: MediaDeviceName, failure: MediaFailure | null) => {
    setFailures((previous) => ({ ...previous, [device]: failure }));
  }, []);

  const handleDeviceFailure = useCallback(
    (failure?: MediaDeviceFailure, kind?: MediaDeviceKind) => {
      // No kind means screen sharing, which its own button handles.
      if (kind === "audioinput") reportFailure("microphone", failure ?? "Other");
      if (kind === "videoinput") reportFailure("camera", failure ?? "Other");
    },
    [reportFailure]
  );

  return (
    <LiveKitRoom
      className="fb-meeting"
      serverUrl={credentials.url}
      token={credentials.token}
      connect
      audio={!preferences.muteMicrophoneOnJoin}
      video={!preferences.turnOffVideoOnJoin}
      options={options}
      onDisconnected={handleDisconnected}
      onError={handleError}
      onMediaDeviceFailure={handleDeviceFailure}
    >
      <CallContent
        meeting={meeting}
        room={room}
        initialPreferences={preferences}
        failures={failures}
        onDeviceFailure={reportFailure}
        onLeave={onLeave}
        onSavePreferences={onSavePreferences}
        onRejoinChoices={onRejoinChoices}
      />
      <RoomAudioRenderer />
    </LiveKitRoom>
  );
}

type CallContentProps = Pick<
  LiveKitMeetingRoomProps,
  "meeting" | "room" | "onLeave" | "onSavePreferences" | "onRejoinChoices"
> & {
  initialPreferences: DevicePreferences;
  failures: DeviceFailures;
  /** Null clears an earlier failure once the device works. */
  onDeviceFailure: (device: MediaDeviceName, failure: MediaFailure | null) => void;
};

function CallContent({
  meeting,
  room,
  initialPreferences,
  failures,
  onDeviceFailure,
  onLeave,
  onSavePreferences,
  onRejoinChoices,
}: CallContentProps) {
  const livekitRoom = useRoomContext();
  const connection = useConnectionState();
  const participants = useParticipants();
  const { localParticipant, isMicrophoneEnabled, isCameraEnabled, isScreenShareEnabled } =
    useLocalParticipant();
  const tracks = useTracks([Track.Source.Camera, Track.Source.ScreenShare]);
  const speaking = useSpeakingParticipants();
  const { canPlayAudio, startAudio } = useAudioPlayback();

  const [shareError, setShareError] = useState<string | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const names = useMemo(() => meetingNames(meeting), [meeting]);
  const isLocal = (participant: Participant) => participant.identity === localParticipant.identity;
  const remotes = participants.filter((participant) => !isLocal(participant));

  // The large tile stays on the last person who spoke while nobody is talking.
  const [lastSpeaker, setLastSpeaker] = useState<string | null>(null);
  const currentSpeaker = speaking.find((participant) => !isLocal(participant))?.identity;
  if (currentSpeaker && currentSpeaker !== lastSpeaker) setLastSpeaker(currentSpeaker);

  // The API doesn't return the call's start, so use the earliest join time seen.
  // TODO(api): use CallSession.started_at once the backend returns it. Someone who
  // joins after the first person left sees a shorter time until then.
  const connected = connection === ConnectionState.Connected;
  const [startedAt, setStartedAt] = useState<number | null>(null);
  if (connected) {
    const joinTimes = participants
      .map((participant) => participant.joinedAt?.getTime() ?? 0)
      .filter((time) => time > 0);
    const earliest = Math.min(...joinTimes);
    if (joinTimes.length > 0 && (startedAt === null || earliest < startedAt)) {
      setStartedAt(earliest);
    }
  }

  const nameOf = (participant: Participant) => participantName(names, participant);
  const labelOf = (participant: Participant) =>
    isLocal(participant) ? `${nameOf(participant)} (You)` : nameOf(participant);

  function cameraOf(participant: Participant) {
    const camera = tracks.find(
      (track) =>
        track.source === Track.Source.Camera &&
        track.participant.identity === participant.identity &&
        !track.publication.isMuted
    );
    if (!camera) return null;
    return <TileVideo track={camera} fit="cover" mirrored={isLocal(participant)} />;
  }

  const sharedScreens = tracks.filter((track) => track.source === Track.Source.ScreenShare);
  const sharedScreen =
    sharedScreens.find((track) => !isLocal(track.participant)) ?? sharedScreens[0];
  const speaker =
    remotes.find((participant) => participant.identity === lastSpeaker) ?? remotes[0];

  let stage: StageTile | null = null;
  if (sharedScreen) {
    const sharer = sharedScreen.participant;
    stage = {
      label: isLocal(sharer) ? "Your screen" : `${nameOf(sharer)}'s screen`,
      initials: "",
      muted: false,
      video: <TileVideo track={sharedScreen} fit="contain" />,
    };
  } else if (speaker) {
    stage = {
      label: nameOf(speaker),
      initials: nameInitials(nameOf(speaker)),
      muted: !speaker.isMicrophoneEnabled,
      video: cameraOf(speaker),
    };
  }

  // Whoever fills the large tile isn't repeated in the row.
  const inRow = sharedScreen
    ? participants
    : participants.filter((participant) => participant !== speaker);
  const tiles: ParticipantTile[] = inRow.map((participant) => ({
    id: participant.identity,
    name: labelOf(participant),
    initials: nameInitials(nameOf(participant)),
    muted: !participant.isMicrophoneEnabled,
    video: cameraOf(participant),
  }));
  const waitingCount = stage
    ? 0
    : Math.max(0, Math.min(names.size - tiles.length, STRIP_TILES - tiles.length));

  function toggleMicrophone() {
    onRejoinChoices({ muteMicrophoneOnJoin: isMicrophoneEnabled });
    localParticipant.setMicrophoneEnabled(!isMicrophoneEnabled).then(
      () => onDeviceFailure("microphone", null),
      (error: unknown) => onDeviceFailure("microphone", mediaFailureFromError(error))
    );
  }

  function toggleCamera() {
    onRejoinChoices({ turnOffVideoOnJoin: isCameraEnabled });
    localParticipant.setCameraEnabled(!isCameraEnabled).then(
      () => onDeviceFailure("camera", null),
      (error: unknown) => onDeviceFailure("camera", mediaFailureFromError(error))
    );
  }

  function toggleScreenShare() {
    setShareError(null);
    localParticipant.setScreenShareEnabled(!isScreenShareEnabled).catch((error: unknown) => {
      // Closing the browser's picker is a normal way to change your mind.
      if (mediaFailureFromError(error) === "PermissionDenied") return;
      setShareError("We couldn't share your screen. This browser or device may not support it.");
    });
  }

  function leave() {
    // Also stops the camera and microphone.
    void livekitRoom.disconnect();
    onLeave();
  }

  const notices: CallNoticeItem[] = [];
  if (connection === ConnectionState.Connecting) {
    notices.push({ id: "connection", message: "Connecting…" });
  } else if (
    connection === ConnectionState.Reconnecting ||
    connection === ConnectionState.SignalReconnecting
  ) {
    notices.push({ id: "connection", message: "Reconnecting…" });
  }
  if (connected && !canPlayAudio) {
    notices.push({
      id: "audio",
      message: "Your browser paused the sound of this call.",
      action: { label: "Turn on sound", onClick: () => void startAudio() },
    });
  }
  if (failures.microphone && !isMicrophoneEnabled) {
    notices.push({
      id: "microphone",
      tone: "error",
      message: mediaFailureMessage("microphone", failures.microphone),
    });
  }
  if (failures.camera && !isCameraEnabled) {
    notices.push({
      id: "camera",
      tone: "error",
      message: mediaFailureMessage("camera", failures.camera),
    });
  }
  if (shareError) {
    notices.push({
      id: "share",
      tone: "error",
      message: shareError,
      onDismiss: () => setShareError(null),
    });
  }

  return (
    <>
      <MeetingsScreen
        room={room}
        stage={stage}
        tiles={tiles}
        waitingCount={waitingCount}
        waitingStatusLabel={connected ? "Waiting for others" : "Connecting"}
        notices={notices}
        timer={startedAt === null ? null : <CallTimer startedAt={startedAt} />}
        settings={
          <CallDeviceSettings
            open={settingsOpen}
            initialPreferences={initialPreferences}
            onSave={onSavePreferences}
            onClose={() => setSettingsOpen(false)}
          />
        }
        controls={
          <MeetingControls
            state={stage ? "active" : "waiting"}
            microphoneOn={isMicrophoneEnabled}
            cameraOn={isCameraEnabled}
            onToggleMicrophone={toggleMicrophone}
            onToggleCamera={toggleCamera}
            screenShareOn={isScreenShareEnabled}
            onToggleScreenShare={toggleScreenShare}
            settingsOpen={settingsOpen}
            onToggleSettings={() => setSettingsOpen((open) => !open)}
            onLeave={leave}
          />
        }
      />
      {/* Separate regions, so only the one that changed is read out. */}
      <p className="fb-meeting-sr-only" role="status" aria-live="polite">
        {isMicrophoneEnabled ? "Microphone on" : "Microphone muted"}
      </p>
      <p className="fb-meeting-sr-only" role="status" aria-live="polite">
        {isCameraEnabled ? "Camera on" : "Camera off"}
      </p>
    </>
  );
}

function TileVideo({
  track,
  fit,
  mirrored = false,
}: {
  track: TrackReference;
  fit: "cover" | "contain";
  mirrored?: boolean;
}) {
  return (
    <VideoTrack
      trackRef={track}
      className="absolute inset-0 h-full w-full"
      style={{ objectFit: fit, transform: mirrored ? "scaleX(-1)" : undefined }}
    />
  );
}
