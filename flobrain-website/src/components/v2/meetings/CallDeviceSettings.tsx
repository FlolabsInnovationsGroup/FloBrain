"use client";

import { useRoomContext } from "@livekit/components-react";
import { useState } from "react";

import { DEVICE_FIELD, DeviceSelect, SpeakerField } from "./lobby/DeviceFields";
import type { DevicePreferences, MediaDeviceKind as DeviceKind } from "./lobby/lobbyTypes";
import { useDeviceOptions } from "./mediaDevices";

const LIVEKIT_KIND: Record<DeviceKind, MediaDeviceKind> = {
  microphone: "audioinput",
  speaker: "audiooutput",
  camera: "videoinput",
};

type CallDeviceSettingsProps = {
  initialPreferences: DevicePreferences;
  onSave: (changes: Partial<DevicePreferences>) => void;
  onClose: () => void;
  /** Kept mounted while closed so the chosen devices are remembered. */
  open: boolean;
};

/** Changes the microphone, speaker or camera during the call and saves the choice. */
export function CallDeviceSettings({
  initialPreferences,
  onSave,
  onClose,
  open,
}: CallDeviceSettingsProps) {
  const room = useRoomContext();
  const devices = useDeviceOptions(open);
  const [chosen, setChosen] = useState<Record<DeviceKind, string>>({
    microphone: initialPreferences.microphoneId,
    speaker: initialPreferences.speakerId,
    camera: initialPreferences.cameraId,
  });
  const [failedKind, setFailedKind] = useState<DeviceKind | null>(null);

  async function switchDevice(kind: DeviceKind, deviceId: string) {
    setFailedKind(null);
    // For inputs "default" is a hint, not an exact id: not every browser has one.
    const target = deviceId || (kind === "speaker" ? "" : "default");
    try {
      const switched = await room.switchActiveDevice(
        LIVEKIT_KIND[kind],
        target,
        deviceId !== ""
      );
      // With the system default any device is a correct answer.
      if (!switched && deviceId !== "") throw new Error("Device not switched");
      setChosen((previous) => ({ ...previous, [kind]: deviceId }));
      onSave({ [DEVICE_FIELD[kind]]: deviceId });
    } catch {
      setFailedKind(kind);
    }
  }

  if (!open) return null;

  const field = (kind: DeviceKind) => ({
    devices,
    value: chosen[kind],
    onChange: (deviceId: string) => void switchDevice(kind, deviceId),
  });

  return (
    // The join page's card styles only apply inside .fb-meeting--lobby.
    <div
      className="fb-meeting fb-meeting--lobby"
      style={{
        position: "absolute",
        top: 0,
        right: 0,
        bottom: 0,
        width: 340,
        height: "auto",
        overflow: "visible",
        background: "transparent",
        pointerEvents: "none",
        zIndex: 5,
      }}
    >
      <section
        className="fb-meeting-lobby-panel pointer-events-auto"
        role="dialog"
        aria-label="Device settings"
        onKeyDown={(event) => {
          if (event.key === "Escape") onClose();
        }}
      >
        <h2 className="fb-meeting-lobby-panel-title">Device settings</h2>
        <div className="fb-meeting-lobby-panel-section">
          <DeviceSelect kind="microphone" {...field("microphone")} />
        </div>
        <SpeakerField {...field("speaker")} />
        <div className="fb-meeting-lobby-panel-section">
          <DeviceSelect kind="camera" {...field("camera")} />
        </div>
        {failedKind ? (
          <p className="fb-meeting-lobby-hint" role="alert">
            We couldn&apos;t switch to that {failedKind}. You&apos;re still using the previous one.
          </p>
        ) : null}
        <div className="fb-meeting-lobby-panel-section">
          <button type="button" className="fb-meeting-lobby-test" onClick={onClose}>
            Close
          </button>
        </div>
      </section>
    </div>
  );
}
