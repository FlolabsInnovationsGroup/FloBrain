"use client";

import { MutedMicIcon } from "../MeetingIcons";
import { DeviceSettingsPanel } from "./DeviceSettingsPanel";
import { useMeetingLobby } from "./MeetingLobbyProvider";

/** Head-and-shoulders placeholder shown instead of a camera feed. */
export function PreviewSilhouette() {
  return (
    <div className="fb-meeting-lobby-silhouette" aria-hidden="true">
      <svg viewBox="0 0 334 454" focusable="false">
        <circle cx="167" cy="76" r="76" fill="currentColor" />
        <circle cx="167" cy="396" r="167" fill="currentColor" />
      </svg>
    </div>
  );
}

/** Join Preview: a simulated camera preview and the device settings card. */
export function JoinPreview() {
  const { lobby, preferences } = useMeetingLobby();
  const videoOff = preferences.turnOffVideoOnJoin;
  const micMuted = preferences.muteMicrophoneOnJoin;

  return (
    <section
      className="fb-meeting-lobby-preview"
      aria-label="Camera preview"
      data-video={videoOff ? "off" : "on"}
    >
      <div className="fb-meeting-lobby-pills">
        <span className="fb-meeting-lobby-pill" data-state={videoOff ? "off" : "on"}>
          <span className="fb-meeting-lobby-pill-dot" aria-hidden="true" />
          {videoOff ? "Camera off" : "Camera preview"}
        </span>
        <span className="fb-meeting-lobby-pill fb-meeting-lobby-pill--name">
          {lobby.currentUser.name} (You)
          {micMuted ? (
            <span className="fb-meeting-lobby-pill-muted" title="Microphone muted">
              <MutedMicIcon size={11} />
              <span className="fb-meeting-sr-only">, microphone muted</span>
            </span>
          ) : null}
        </span>
      </div>

      <PreviewSilhouette />

      <p className="fb-meeting-lobby-note">
        If the host hasn&apos;t started the meeting, please wait in this room.
      </p>

      <DeviceSettingsPanel />
    </section>
  );
}
