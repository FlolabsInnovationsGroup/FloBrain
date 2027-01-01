"use client";

import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

import type { LiveKitCredentials } from "@/lib/api/livekit";
import type { DevicePreferences } from "./lobby/lobbyTypes";

export type CallSession = {
  credentials: LiveKitCredentials;
  /** What the user chose before joining, even if saving it is still in progress. */
  preferences: DevicePreferences;
};

type CallSessionContextValue = {
  session: CallSession | null;
  startSession: (session: CallSession) => void;
  endSession: () => void;
};

const CallSessionContext = createContext<CallSessionContextValue | null>(null);

/**
 * Hands the LiveKit token from the join screens to the room. It lives in the
 * [meetingId] layout and in React state only, so a reload forgets the token.
 */
export function CallSessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<CallSession | null>(null);
  const value = useMemo<CallSessionContextValue>(
    () => ({ session, startSession: setSession, endSession: () => setSession(null) }),
    [session]
  );
  return <CallSessionContext.Provider value={value}>{children}</CallSessionContext.Provider>;
}

export function useCallSession(): CallSessionContextValue {
  const value = useContext(CallSessionContext);
  if (!value) throw new Error("useCallSession must be used inside <CallSessionProvider>.");
  return value;
}
