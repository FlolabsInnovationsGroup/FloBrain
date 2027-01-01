"use client";

import type { LocalVideoTrack } from "livekit-client";
import { useEffect, useRef } from "react";

import { CallNotices, type CallNoticeItem } from "../CallNotice";
import { mediaFailureMessage } from "../callMessages";
import { MutedMicIcon } from "../MeetingIcons";
import { nameInitials } from "../participantNames";
import { DeviceSettingsPanel } from "./DeviceSettingsPanel";
import { useMeetingLobby } from "./MeetingLobbyProvider";
import { usePreviewTrack } from "./usePreviewTrack";

function CameraPreview({ track }: { track: LocalVideoTrack }) {
  const video = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const element = video.current;
    if (!element) return;
    track.attach(element);
    return () => {
      track.detach(element);
    };
  }, [track]);

  return (
    <video
      ref={video}
      className="absolute inset-0 h-full w-full -scale-x-100 object-cover"
      aria-label="Your camera"
      autoPlay
      muted
      playsInline
    />
  );
}

/** Join Preview: the live camera preview and the device settings card. */
export function JoinPreview() {
  const { lobby, preferences } = useMeetingLobby();
  const videoOff = preferences.turnOffVideoOnJoin;
  const micMuted = preferences.muteMicrophoneOnJoin;
  const camera = usePreviewTrack("camera", !videoOff, preferences.cameraId);
  const microphone = usePreviewTrack("microphone", !micMuted, preferences.microphoneId);
  const name = lobby.currentUserName;

  const notices: CallNoticeItem[] = [];
  if (microphone.failure) {
    notices.push({
      id: "microphone",
      tone: "error",
      message: mediaFailureMessage("microphone", microphone.failure),
    });
  }
  if (camera.failure) {
    notices.push({
      id: "camera",
      tone: "error",
      message: mediaFailureMessage("camera", camera.failure),
    });
  }

  return (
    <section
      className="fb-meeting-lobby-preview"
      aria-label="Camera preview"
      data-video={camera.track ? "on" : "off"}
    >
      {camera.track ? (
        <CameraPreview track={camera.track} />
      ) : (
        <div
          className="fb-meeting-tile-person text-6xl font-semibold"
          data-testid="preview-initials"
          aria-hidden="true"
        >
          {nameInitials(name)}
        </div>
      )}

      <div className="fb-meeting-lobby-pills">
        <span
          className="fb-meeting-lobby-pill"
          data-state={videoOff || camera.failure ? "off" : "on"}
        >
          <span className="fb-meeting-lobby-pill-dot" aria-hidden="true" />
          {videoOff || camera.failure ? "Camera off" : "Camera preview"}
        </span>
        <span className="fb-meeting-lobby-pill fb-meeting-lobby-pill--name">
          {name ? `${name} (You)` : "You"}
          {micMuted || microphone.failure ? (
            <span className="fb-meeting-lobby-pill-muted" title="Microphone muted">
              <MutedMicIcon size={11} />
              <span className="fb-meeting-sr-only">, microphone muted</span>
            </span>
          ) : null}
        </span>
      </div>

      <p className="fb-meeting-lobby-note">
        If the host hasn&apos;t started the meeting, please wait in this room.
      </p>

      <DeviceSettingsPanel
        microphoneTrack={microphone.track}
        accessGranted={Boolean(camera.track || microphone.track)}
      />
      <CallNotices notices={notices} />
    </section>
  );
}
