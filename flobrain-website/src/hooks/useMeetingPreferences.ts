"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";

import type { DevicePreferences } from "@/components/v2/meetings/lobby/lobbyTypes";
import {
  fetchMeetingPreferences,
  meetingKeys,
  saveMeetingPreferences,
  type MeetingPreferencesApi,
} from "@/lib/api/meetings";
import { retryUnlessClientError } from "./useMeetingDetail";

export const DEFAULT_DEVICE_PREFERENCES: DevicePreferences = {
  microphoneId: "",
  speakerId: "",
  cameraId: "",
  muteMicrophoneOnJoin: false,
  turnOffVideoOnJoin: false,
};

function fromApi(api: MeetingPreferencesApi): DevicePreferences {
  return {
    microphoneId: api.microphone_id,
    speakerId: api.speaker_id,
    cameraId: api.camera_id,
    muteMicrophoneOnJoin: api.mute_microphone_on_join,
    turnOffVideoOnJoin: api.turn_off_video_on_join,
  };
}

function toApi(preferences: DevicePreferences): MeetingPreferencesApi {
  return {
    microphone_id: preferences.microphoneId,
    speaker_id: preferences.speakerId,
    camera_id: preferences.cameraId,
    mute_microphone_on_join: preferences.muteMicrophoneOnJoin,
    turn_off_video_on_join: preferences.turnOffVideoOnJoin,
  };
}

async function loadPreferences(): Promise<DevicePreferences> {
  return fromApi(await fetchMeetingPreferences());
}

/** The user's saved devices and join choices (GET/PUT /api/meetings/preferences/). */
export function useMeetingPreferences() {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: meetingKeys.preferences,
    queryFn: loadPreferences,
    staleTime: Infinity,
    retry: retryUnlessClientError,
  });

  const { mutate, isError: saveFailed } = useMutation({
    // One save at a time, in order, so an older choice never lands last.
    scope: { id: "meeting-preferences" },
    mutationFn: async (changes: Partial<DevicePreferences>) => {
      // The cache already holds the changes. Without it, read what is saved first:
      // PUT would otherwise reset the fields we don't know about.
      const cached = queryClient.getQueryData<DevicePreferences>(meetingKeys.preferences);
      const next = cached ?? { ...(await loadPreferences()), ...changes };
      await saveMeetingPreferences(toApi(next));
    },
  });

  const save = useCallback(
    (changes: Partial<DevicePreferences>) => {
      queryClient.setQueryData<DevicePreferences>(meetingKeys.preferences, (previous) =>
        previous ? { ...previous, ...changes } : previous
      );
      mutate(changes);
    },
    [mutate, queryClient]
  );

  return {
    preferences: query.data ?? DEFAULT_DEVICE_PREFERENCES,
    isLoading: query.isLoading,
    save,
    saveFailed,
  };
}
