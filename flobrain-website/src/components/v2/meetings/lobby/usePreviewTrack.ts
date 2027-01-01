"use client";

import {
  createLocalAudioTrack,
  createLocalVideoTrack,
  type LocalAudioTrack,
  type LocalVideoTrack,
} from "livekit-client";
import { useEffect, useState } from "react";

import { mediaFailureFromError, type MediaFailure } from "../callMessages";
import { useMeetingLobby } from "./MeetingLobbyProvider";

const CREATE_TRACK = {
  microphone: (deviceId: string): Promise<LocalAudioTrack> =>
    createLocalAudioTrack({ deviceId: deviceId || undefined }),
  camera: (deviceId: string): Promise<LocalVideoTrack> =>
    createLocalVideoTrack({ deviceId: deviceId || undefined }),
};

type PreviewTracks = { microphone: LocalAudioTrack; camera: LocalVideoTrack };

type PreviewState<T> = { track: T | null; failure: MediaFailure | null };

/** Runs the chosen camera or microphone while `enabled`, and stops it afterwards. */
export function usePreviewTrack<K extends keyof PreviewTracks>(
  kind: K,
  enabled: boolean,
  deviceId: string
): PreviewState<PreviewTracks[K]> {
  const { registerPreviewTrack } = useMeetingLobby();
  const [state, setState] = useState<PreviewState<PreviewTracks[K]>>({
    track: null,
    failure: null,
  });

  useEffect(() => {
    if (!enabled) return;
    let disposed = false;
    let release: (() => void) | undefined;
    const create = CREATE_TRACK[kind] as (id: string) => Promise<PreviewTracks[K]>;

    create(deviceId).then(
      (track) => {
        if (disposed) {
          track.stop();
          return;
        }
        release = registerPreviewTrack(track);
        setState({ track, failure: null });
      },
      (error: unknown) => {
        if (!disposed) setState({ track: null, failure: mediaFailureFromError(error) });
      }
    );

    return () => {
      disposed = true;
      release?.();
      setState({ track: null, failure: null });
    };
  }, [kind, enabled, deviceId, registerPreviewTrack]);

  return state;
}
