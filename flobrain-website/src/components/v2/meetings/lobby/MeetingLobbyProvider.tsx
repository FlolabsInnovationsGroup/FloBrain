"use client";

import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

import type { DevicePreferences, MeetingLobbyData } from "./lobbyTypes";

type MeetingLobbyContextValue = {
  lobby: MeetingLobbyData;
  preferences: DevicePreferences;
  updatePreferences: (changes: Partial<DevicePreferences>) => void;
  /** Base path of the join screens, e.g. "/meetings/ux-ui-design-weekly". */
  basePath: string;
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
  const [preferences, setPreferences] = useState<DevicePreferences>(lobby.defaultPreferences);

  const value = useMemo<MeetingLobbyContextValue>(
    () => ({
      lobby,
      preferences,
      updatePreferences: (changes) => setPreferences((previous) => ({ ...previous, ...changes })),
      basePath: `/meetings/${encodeURIComponent(lobby.meeting.id)}`,
    }),
    [lobby, preferences]
  );

  return <MeetingLobbyContext.Provider value={value}>{children}</MeetingLobbyContext.Provider>;
}

export function useMeetingLobby(): MeetingLobbyContextValue {
  const value = useContext(MeetingLobbyContext);
  if (!value) throw new Error("useMeetingLobby must be used inside <MeetingLobbyProvider>.");
  return value;
}
