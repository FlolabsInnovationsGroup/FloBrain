"use client";

import { useQuery } from "@tanstack/react-query";
import { notFound } from "next/navigation";
import { useEffect, useRef, type ReactNode } from "react";

import { useCurrentUser } from "@/hooks/useCurrentUser";
import { retryUnlessClientError, useMeetingDetail } from "@/hooks/useMeetingDetail";
import { useMeetingPreferences } from "@/hooks/useMeetingPreferences";
import { mapWaitingRoom } from "@/hooks/useWaitingRoom";
import {
  fetchRecentRecordings,
  fetchUpcomingOccurrences,
  fetchWaitingRoom,
  meetingKeys,
} from "@/lib/api/meetings";
import { useCallSession } from "../CallSessionProvider";
import { MeetingLoadState } from "../MeetingLoadState";
import { isMeetingId, useMeetingAt } from "../meetingPaths";
import { toRecording, toUpcomingList } from "../meetingViewModel";
import { safeName } from "../participantNames";
import type { WaitingRoomInfo } from "./lobbyTypes";
import { MeetingLobbyProvider } from "./MeetingLobbyProvider";

const UPCOMING_LIMIT = 4;
const RECORDINGS_LIMIT = 3;
const WAITING_ROOM_REFRESH_MS = 20_000;

/** Used when the waiting room can't be read, so it never blocks joining. */
const EMPTY_WAITING_ROOM: WaitingRoomInfo = {
  now: new Date(0).toISOString(),
  currentMeeting: null,
  estimatedWaitMinutes: 0,
  participants: [],
  invitedCount: 0,
};

/** Loads everything the join screens show, then provides it to them. */
export function MeetingLobbyLoader({
  meetingId,
  children,
}: {
  meetingId: string;
  children: ReactNode;
}) {
  if (!isMeetingId(meetingId)) notFound();

  const at = useMeetingAt();
  const detail = useMeetingDetail(meetingId, at);
  const profile = useCurrentUser();
  const preferences = useMeetingPreferences();
  const upcoming = useQuery({
    queryKey: meetingKeys.upcoming(UPCOMING_LIMIT),
    queryFn: () => fetchUpcomingOccurrences(UPCOMING_LIMIT),
    retry: retryUnlessClientError,
  });
  const recordings = useQuery({
    queryKey: meetingKeys.recentRecordings(RECORDINGS_LIMIT),
    queryFn: () => fetchRecentRecordings(RECORDINGS_LIMIT),
    retry: retryUnlessClientError,
  });
  const startsAt = detail.data?.starts_at ?? "";
  const waitingRoom = useQuery({
    queryKey: meetingKeys.waitingRoom(meetingId, startsAt),
    queryFn: () => fetchWaitingRoom(meetingId, startsAt),
    enabled: startsAt !== "",
    refetchInterval: WAITING_ROOM_REFRESH_MS,
    retry: retryUnlessClientError,
  });

  // Coming back from the room: forget that call's token.
  const { endSession } = useCallSession();
  const endPreviousSession = useRef(endSession);
  useEffect(() => endPreviousSession.current(), []);

  const meeting = detail.data;
  if (!meeting || preferences.isLoading || waitingRoom.isLoading) {
    return (
      <MeetingLoadState
        meetingId={meetingId}
        at={at}
        error={meeting ? null : detail.error}
        onRetry={() => void detail.refetch()}
      />
    );
  }

  return (
    <MeetingLobbyProvider
      lobby={{
        meeting: {
          id: meetingId,
          title: meeting.title,
          startsAt: meeting.starts_at,
          host: { id: meeting.host.id, name: meeting.host.name },
        },
        at,
        currentUserName: safeName(profile.data?.fullName),
        ...toUpcomingList(upcoming.data),
        recordings: (recordings.data ?? []).map(toRecording),
        defaultPreferences: preferences.preferences,
        waitingRoom: waitingRoom.data ? mapWaitingRoom(waitingRoom.data) : EMPTY_WAITING_ROOM,
      }}
    >
      {children}
    </MeetingLobbyProvider>
  );
}
