"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { useCallSession } from "@/components/v2/meetings/CallSessionProvider";
import { tokenErrorMessage } from "@/components/v2/meetings/callMessages";
import type { DevicePreferences } from "@/components/v2/meetings/lobby/lobbyTypes";
import { meetingPath } from "@/components/v2/meetings/meetingPaths";
import { apiErrorStatus } from "@/lib/api/common";
import { fetchLiveKitToken } from "@/lib/api/livekit";

/**
 * Fetches a LiveKit token when the user asks to join (never on page load) and
 * stores it in the in-memory call session.
 */
export function useJoinCall(meetingId: string, at: string | null) {
  const router = useRouter();
  const { startSession } = useCallSession();
  const { mutate, isPending, error } = useMutation({
    mutationFn: () => fetchLiveKitToken(meetingId),
    gcTime: 0,
  });

  /** `onReady` runs once the token is here and before the call can connect. */
  function join(preferences: DevicePreferences, onReady?: () => void) {
    if (isPending) return;
    mutate(undefined, {
      onSuccess: (credentials) => {
        onReady?.();
        startSession({ credentials, preferences });
      },
      onError: (failure) => {
        if (apiErrorStatus(failure) === 401) {
          router.push(`/signin?redirect=${encodeURIComponent(meetingPath(meetingId, at, "join"))}`);
        }
      },
    });
  }

  return { join, isJoining: isPending, joinError: error ? tokenErrorMessage(error) : null };
}
