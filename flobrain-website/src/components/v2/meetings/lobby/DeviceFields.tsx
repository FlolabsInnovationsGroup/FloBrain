"use client";

import { ChevronDown } from "lucide-react";
import { useId, useState } from "react";

import { playTestTone } from "../mediaDevices";
import type { DevicePreferences, MediaDeviceKind, MediaDeviceOption } from "./lobbyTypes";

export const DEVICE_FIELD = {
  microphone: "microphoneId",
  speaker: "speakerId",
  camera: "cameraId",
} as const satisfies Record<MediaDeviceKind, keyof DevicePreferences>;

const DEVICE_LABEL: Record<MediaDeviceKind, string> = {
  microphone: "Microphone",
  speaker: "Speaker",
  camera: "Camera",
};

type DeviceSelectProps = {
  kind: MediaDeviceKind;
  devices: readonly MediaDeviceOption[];
  /** Chosen device id; "" is the system default. */
  value: string;
  onChange: (deviceId: string) => void;
};

/** One device picker, used on the join page and during the call. */
export function DeviceSelect({ kind, devices, value, onChange }: DeviceSelectProps) {
  const id = useId();
  const options = devices.filter((device) => device.kind === kind);
  // A saved device that isn't plugged in falls back to the default.
  const selected = options.some((device) => device.id === value) ? value : "";

  return (
    <div className="fb-meeting-lobby-select">
      <label htmlFor={id} className="fb-meeting-lobby-label">
        {DEVICE_LABEL[kind]}
      </label>
      <div className="fb-meeting-lobby-select-control">
        <select id={id} value={selected} onChange={(event) => onChange(event.target.value)}>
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

/** Speaker picker with a Test button that plays through the chosen speaker. */
export function SpeakerField({ devices, value, onChange }: Omit<DeviceSelectProps, "kind">) {
  const [status, setStatus] = useState<"idle" | "playing" | "failed">("idle");
  const speakers = devices.filter((device) => device.kind === "speaker");
  const speaker = speakers.find((device) => device.id === value) ?? speakers[0];

  function handleTest() {
    setStatus("playing");
    playTestTone(speaker?.id ?? "").then(
      () => setStatus("idle"),
      () => setStatus("failed")
    );
  }

  return (
    <>
      <div className="fb-meeting-lobby-panel-section fb-meeting-lobby-speaker">
        <DeviceSelect kind="speaker" devices={devices} value={value} onChange={onChange} />
        <button
          type="button"
          className="fb-meeting-lobby-test"
          aria-pressed={status === "playing"}
          disabled={status === "playing"}
          onClick={handleTest}
        >
          {status === "playing" ? "Playing…" : "Test"}
        </button>
      </div>
      <p className="fb-meeting-sr-only" role="status" aria-live="polite">
        {status === "playing" ? `Playing a test sound on ${speaker?.label ?? "your speaker"}` : ""}
      </p>
      {status === "failed" ? (
        <p className="fb-meeting-lobby-hint" role="alert">
          We couldn&apos;t play a sound on this speaker. Try another one.
        </p>
      ) : null}
    </>
  );
}
