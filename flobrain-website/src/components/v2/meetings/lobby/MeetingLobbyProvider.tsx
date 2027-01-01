"use client";

import { useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { useJoinCall } from "@/hooks/useJoinCall";
import { useMeetingPreferences } from "@/hooks/useMeetingPreferences";
import { meetingPath } from "../meetingPaths";
import type { DevicePreferences, MeetingLobbyData } from "./lobbyTypes";

/** A running preview camera or microphone. */
export type PreviewTrack = { stop: () => void };

type MeetingLobbyContextValue = {
  lobby: MeetingLobbyData;
  preferences: DevicePreferences;
  updatePreferences: (changes: Partial<DevicePreferences>) => void;
  preferencesSaveFailed: boolean;
  roomPath: string;
  joinPath: string;
  waitingPath: string;
  /** Fetches a token, stops the preview and opens the room. */
  enterRoom: () => void;
  isEntering: boolean;
  enterError: string | null;
  /** Lets entering the room stop a preview track. Returns a cleanup that stops it too. */
  registerPreviewTrack: (track: PreviewTrack) => () => void;
};

const MeetingLobbyContext = createContext<MeetingLobbyContextValue | null>(null);

/**
 * Holds the meeting and the user's device choices for the join screens. It lives in
 * the route layout, so choices survive moving between Join Preview and the waiting room.
 */
export function MeetingLobbyProvider({
  lobby,
  children,
}: {
  lobby: MeetingLobbyData;
  children: ReactNode;
}) {
  const router = useRouter();
  const [preferences, setPreferences] = useState<DevicePreferences>(lobby.defaultPreferences);
  const { save, saveFailed } = useMeetingPreferences();
  const { id } = lobby.meeting;
  const { join, isJoining, joinError } = useJoinCall(id, lobby.at);
  const previewTracks = useRef(new Set<PreviewTrack>());
  const previewClosed = useRef(false);

  const registerPreviewTrack = useCallback((track: PreviewTrack) => {
    // The camera can finish starting after the user has already entered the room.
    if (previewClosed.current) track.stop();
    else previewTracks.current.add(track);
    return () => {
      previewTracks.current.delete(track);
      track.stop();
    };
  }, []);

  const value = useMemo<MeetingLobbyContextValue>(() => {
    const roomPath = meetingPath(id, lobby.at);
    return {
      lobby,
      preferences,
      updatePreferences: (changes) => {
        setPreferences((previous) => ({ ...previous, ...changes }));
        save(changes);
      },
      preferencesSaveFailed: saveFailed,
      roomPath,
      joinPath: meetingPath(id, lobby.at, "join"),
      waitingPath: meetingPath(id, lobby.at, "waiting"),
      enterRoom: () =>
        join(preferences, () => {
          // Free the camera and microphone before the call opens them.
          previewClosed.current = true;
          previewTracks.current.forEach((track) => track.stop());
          previewTracks.current.clear();
          router.push(roomPath);
        }),
      isEntering: isJoining,
      enterError: joinError,
      registerPreviewTrack,
    };
  }, [id, lobby, preferences, save, saveFailed, join, isJoining, joinError, router, registerPreviewTrack]);

  return <MeetingLobbyContext.Provider value={value}>{children}</MeetingLobbyContext.Provider>;
}

export function useMeetingLobby(): MeetingLobbyContextValue {
  const value = useContext(MeetingLobbyContext);
  if (!value) throw new Error("useMeetingLobby must be used inside <MeetingLobbyProvider>.");
  return value;
}
