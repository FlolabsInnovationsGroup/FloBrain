"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { notFound, useRouter } from "next/navigation";
import { useCallback, useState } from "react";

import { useJoinCall } from "@/hooks/useJoinCall";
import { retryUnlessClientError, useMeetingDetail } from "@/hooks/useMeetingDetail";
import { useMeetingPreferences } from "@/hooks/useMeetingPreferences";
import { fetchUpcomingOccurrences, meetingKeys } from "@/lib/api/meetings";
import { MeetingPageMessage, type CallNoticeItem } from "./CallNotice";
import { useCallSession } from "./CallSessionProvider";
import { CALL_END_MESSAGES, type CallEndReason } from "./callMessages";
import type { DevicePreferences } from "./lobby/lobbyTypes";
import { MeetingControls } from "./MeetingControls";
import { MeetingLoadState } from "./MeetingLoadState";
import { STRIP_TILES } from "./MeetingParticipantStrip";
import { isMeetingId, MEETINGS_HOME, useMeetingAt } from "./meetingPaths";
import { MeetingsScreen } from "./MeetingsScreen";
import { toRoomInfo } from "./meetingViewModel";
import { meetingNames } from "./participantNames";

const LiveKitMeetingRoom = dynamic(
  () => import("./LiveKitMeetingRoom").then((module) => module.LiveKitMeetingRoom),
  {
    ssr: false,
    loading: () => (
      <MeetingPageMessage>
        <p role="status">Connecting…</p>
      </MeetingPageMessage>
    ),
  }
);

const UPCOMING_LIMIT = 4;

/**
 * /meetings/[meetingId]. Arriving from the join screens the token is already in
 * memory and the call starts. Opened directly, it offers Join Now first.
 */
export function MeetingRoom({ meetingId }: { meetingId: string }) {
  if (!isMeetingId(meetingId)) notFound();

  const at = useMeetingAt();
  const router = useRouter();
  const detail = useMeetingDetail(meetingId, at);
  const upcoming = useQuery({
    queryKey: meetingKeys.upcoming(UPCOMING_LIMIT),
    queryFn: () => fetchUpcomingOccurrences(UPCOMING_LIMIT),
    retry: retryUnlessClientError,
  });
  const saved = useMeetingPreferences();
  const { session, endSession } = useCallSession();
  const { join, isJoining, joinError } = useJoinCall(meetingId, at);
  const [ended, setEnded] = useState<CallEndReason | null>(null);
  /** Mute and camera choices made on this page or during the call; not saved. */
  const [choices, setChoices] = useState<Partial<DevicePreferences>>({});

  const addChoices = useCallback(
    (changes: Partial<DevicePreferences>) => setChoices((previous) => ({ ...previous, ...changes })),
    []
  );

  const handleEnded = useCallback(
    (reason: CallEndReason) => {
      setEnded(reason);
      endSession();
    },
    [endSession]
  );

  const meeting = detail.data;
  if (!meeting) {
    return (
      <MeetingLoadState
        meetingId={meetingId}
        at={at}
        error={detail.error}
        onRetry={() => void detail.refetch()}
      />
    );
  }

  const room = toRoomInfo(meeting, upcoming.data);

  // Leaving unmounts the [meetingId] layout, which forgets the token.
  const leave = () => router.push(MEETINGS_HOME);

  if (session) {
    return (
      <LiveKitMeetingRoom
        meeting={meeting}
        room={room}
        session={session}
        onLeave={leave}
        onEnded={handleEnded}
        onSavePreferences={saved.save}
        onRejoinChoices={addChoices}
      />
    );
  }

  const preferences = { ...saved.preferences, ...choices };
  const joinNow = () => join(preferences, () => setEnded(null));
  const notices: CallNoticeItem[] = [
    {
      id: "join",
      tone: ended ? "error" : "info",
      message: ended ? CALL_END_MESSAGES[ended] : "You're not in the call yet.",
      action: {
        label: isJoining ? "Joining…" : ended ? "Rejoin" : "Join Now",
        onClick: joinNow,
        disabled: isJoining || saved.isLoading,
      },
    },
  ];
  if (joinError) notices.push({ id: "join-error", tone: "error", message: joinError });

  return (
    <MeetingsScreen
      room={room}
      stage={null}
      tiles={[]}
      waitingCount={Math.min(STRIP_TILES, meetingNames(meeting).size)}
      waitingStatusLabel={ended ? "Not connected" : "Waiting to start"}
      notices={notices}
      onEnterRoom={isJoining || saved.isLoading ? undefined : joinNow}
      controls={
        <MeetingControls
          state="waiting"
          microphoneOn={!preferences.muteMicrophoneOnJoin}
          cameraOn={!preferences.turnOffVideoOnJoin}
          onToggleMicrophone={() =>
            addChoices({ muteMicrophoneOnJoin: !preferences.muteMicrophoneOnJoin })
          }
          onToggleCamera={() =>
            addChoices({ turnOffVideoOnJoin: !preferences.turnOffVideoOnJoin })
          }
          onLeave={leave}
        />
      }
    />
  );
}
