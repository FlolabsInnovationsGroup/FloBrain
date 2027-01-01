"use client";

import { useEffect, useState } from "react";

import type { MediaDeviceKind as DeviceKind, MediaDeviceOption } from "./lobby/lobbyTypes";

const KINDS: Partial<Record<MediaDeviceInfo["kind"], DeviceKind>> = {
  audioinput: "microphone",
  audiooutput: "speaker",
  videoinput: "camera",
};

const NUMBERED_LABEL: Record<DeviceKind, string> = {
  microphone: "Microphone",
  speaker: "Speaker",
  camera: "Camera",
};

const SYSTEM_DEFAULTS: readonly MediaDeviceOption[] = (
  ["microphone", "speaker", "camera"] as const
).map((kind) => ({ id: "", kind, label: "System default" }));

/** Chrome lists these aliases next to the real devices; "System default" covers them. */
const ALIASES = new Set(["", "default", "communications"]);

export function toDeviceOptions(devices: readonly MediaDeviceInfo[]): MediaDeviceOption[] {
  const counts: Record<DeviceKind, number> = { microphone: 0, speaker: 0, camera: 0 };
  const options = [...SYSTEM_DEFAULTS];
  for (const device of devices) {
    const kind = KINDS[device.kind];
    if (!kind || ALIASES.has(device.deviceId)) continue;
    counts[kind] += 1;
    // Labels are empty until the user allows access.
    const label = device.label || `${NUMBERED_LABEL[kind]} ${counts[kind]}`;
    options.push({ id: device.deviceId, kind, label });
  }
  return options;
}

/**
 * The browser's microphones, speakers and cameras, kept up to date as they are
 * plugged in. Change `refreshKey` after access is granted to read the real labels.
 */
export function useDeviceOptions(refreshKey: unknown): readonly MediaDeviceOption[] {
  const [options, setOptions] = useState<readonly MediaDeviceOption[]>(SYSTEM_DEFAULTS);

  useEffect(() => {
    const media = navigator.mediaDevices;
    if (!media?.enumerateDevices) return;
    let disposed = false;
    const refresh = () => {
      media.enumerateDevices().then(
        (devices) => {
          if (!disposed) setOptions(toDeviceOptions(devices));
        },
        () => {
          /* keep the last list */
        }
      );
    };
    refresh();
    media.addEventListener?.("devicechange", refresh);
    return () => {
      disposed = true;
      media.removeEventListener?.("devicechange", refresh);
    };
  }, [refreshKey]);

  return options;
}

const TEST_TONE_SECONDS = 1.5;

/** Plays a short tone through one speaker ("" = system default). Resolves when it ends. */
export async function playTestTone(speakerId: string): Promise<void> {
  const context = new AudioContext();
  const audio = new Audio();
  try {
    const output = context.createMediaStreamDestination();
    const gain = context.createGain();
    gain.gain.value = 0.2;
    const tone = context.createOscillator();
    tone.frequency.value = 440;
    tone.connect(gain).connect(output);
    audio.srcObject = output.stream;
    if (speakerId) await audio.setSinkId(speakerId);
    await context.resume();
    await audio.play();
    await new Promise<void>((resolve) => {
      tone.onended = () => resolve();
      tone.start();
      tone.stop(context.currentTime + TEST_TONE_SECONDS);
    });
  } finally {
    audio.pause();
    audio.srcObject = null;
    await context.close();
  }
}
