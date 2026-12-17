"use client";

import { ChevronDown } from "lucide-react";
import { useEffect, useId, useState } from "react";

import { formatLongDate, formatTime } from "./lobbyFormat";
import type { DevicePreferences, MediaDeviceKind } from "./lobbyTypes";
import { useMeetingLobby } from "./MeetingLobbyProvider";
import { MicLevelMeter } from "./MicLevelMeter";
import { Switch } from "./Switch";

/** How long the simulated speaker test "plays". */
export const SPEAKER_TEST_MS = 3000;

type DeviceField = "microphoneId" | "speakerId" | "cameraId";

const DEVICE_FIELD: Record<MediaDeviceKind, DeviceField> = {
  microphone: "microphoneId",
  speaker: "speakerId",
  camera: "cameraId",
};

function DeviceSelect({ kind, label }: { kind: MediaDeviceKind; label: string }) {
  const { lobby, preferences, updatePreferences } = useMeetingLobby();
  const id = useId();
  const field = DEVICE_FIELD[kind];
  const options = lobby.devices.filter((device) => device.kind === kind);

  return (
    <div className="fb-meeting-lobby-select">
      <label htmlFor={id} className="fb-meeting-lobby-label">
        {label}
      </label>
      <div className="fb-meeting-lobby-select-control">
        <select
          id={id}
          value={preferences[field]}
          onChange={(event) => {
            const changes: Partial<DevicePreferences> = {};
            changes[field] = event.target.value;
            updatePreferences(changes);
          }}
        >
          {options.map((device) => (
            <option key={device.id} value={device.id}>
              {device.label}
            </option>
          ))}
        </select>
        <ChevronDown size={12} aria-hidden="true" />
      </div>
    </div>
  );
}

/** White card on the preview: meeting info, device pickers and join preferences. */
export function DeviceSettingsPanel() {
  const { lobby, preferences, updatePreferences } = useMeetingLobby();
  const { meeting } = lobby;
  const [testingSpeaker, setTestingSpeaker] = useState(false);
  const micOn = !preferences.muteMicrophoneOnJoin;
  const speakerLabel =
    lobby.devices.find((device) => device.id === preferences.speakerId)?.label ?? "your speaker";

  useEffect(() => {
    if (!testingSpeaker) return;
    const timer = window.setTimeout(() => setTestingSpeaker(false), SPEAKER_TEST_MS);
    return () => window.clearTimeout(timer);
  }, [testingSpeaker]);

  return (
    <section className="fb-meeting-lobby-panel" aria-labelledby="meeting-lobby-panel-title">
      <h2 id="meeting-lobby-panel-title" className="fb-meeting-lobby-panel-title">
        {meeting.title}
      </h2>
      <p className="fb-meeting-lobby-panel-meta">
        <time dateTime={meeting.startsAt}>
          {formatLongDate(meeting.startsAt)} · {formatTime(meeting.startsAt)}
        </time>
      </p>
      <p className="fb-meeting-lobby-panel-meta">Host: {meeting.host.name}</p>

      <div className="fb-meeting-lobby-panel-section">
        <DeviceSelect kind="microphone" label="Microphone" />
        <MicLevelMeter active={micOn} />
        <p className="fb-meeting-lobby-hint">
          {micOn ? "Say something to test your microphone" : "Your microphone is muted"}
        </p>
      </div>

      <div className="fb-meeting-lobby-panel-section fb-meeting-lobby-speaker">
        <DeviceSelect kind="speaker" label="Speaker" />
        <button
          type="button"
          className="fb-meeting-lobby-test"
          aria-pressed={testingSpeaker}
          onClick={() => setTestingSpeaker(true)}
        >
          {testingSpeaker ? "Playing…" : "Test"}
        </button>
      </div>
      <p className="fb-meeting-sr-only" role="status" aria-live="polite">
        {testingSpeaker ? `Playing a test sound on ${speakerLabel}` : ""}
      </p>

      <div className="fb-meeting-lobby-panel-section">
        <DeviceSelect kind="camera" label="Camera" />
      </div>

      <div className="fb-meeting-lobby-switches">
        <Switch
          label="Mute my microphone when I join"
          checked={preferences.muteMicrophoneOnJoin}
          onChange={(checked) => updatePreferences({ muteMicrophoneOnJoin: checked })}
        />
        <Switch
          label="Turn off my video when I join"
          checked={preferences.turnOffVideoOnJoin}
          onChange={(checked) => updatePreferences({ turnOffVideoOnJoin: checked })}
        />
      </div>
    </section>
  );
}
