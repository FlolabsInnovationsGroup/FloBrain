"use client";

import type { LocalAudioTrack } from "livekit-client";

import { useDeviceOptions } from "../mediaDevices";
import { DEVICE_FIELD, DeviceSelect, SpeakerField } from "./DeviceFields";
import { formatLongDate, formatTime } from "./lobbyFormat";
import type { MediaDeviceKind } from "./lobbyTypes";
import { useMeetingLobby } from "./MeetingLobbyProvider";
import { MicLevelMeter } from "./MicLevelMeter";
import { Switch } from "./Switch";

type DeviceSettingsPanelProps = {
  /** The preview microphone; null while muted, blocked or starting. */
  microphoneTrack: LocalAudioTrack | null;
  /** The browser only reveals device names after access is allowed. */
  accessGranted: boolean;
};

/** White card on the preview: meeting info, device pickers and join preferences. */
export function DeviceSettingsPanel({ microphoneTrack, accessGranted }: DeviceSettingsPanelProps) {
  const { lobby, preferences, updatePreferences, preferencesSaveFailed } = useMeetingLobby();
  const { meeting } = lobby;
  const devices = useDeviceOptions(accessGranted);
  const micOn = !preferences.muteMicrophoneOnJoin;

  const field = (kind: MediaDeviceKind) => ({
    devices,
    value: preferences[DEVICE_FIELD[kind]],
    onChange: (deviceId: string) => updatePreferences({ [DEVICE_FIELD[kind]]: deviceId }),
  });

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
        <DeviceSelect kind="microphone" {...field("microphone")} />
        <MicLevelMeter track={microphoneTrack} />
        <p className="fb-meeting-lobby-hint">
          {micOn ? "Say something to test your microphone" : "Your microphone is muted"}
        </p>
      </div>

      <SpeakerField {...field("speaker")} />

      <div className="fb-meeting-lobby-panel-section">
        <DeviceSelect kind="camera" {...field("camera")} />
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
      {preferencesSaveFailed ? (
        <p className="fb-meeting-lobby-hint" role="status">
          We couldn&apos;t save these settings. They still apply to this call.
        </p>
      ) : null}
    </section>
  );
}
