"use client";

import { useQuery } from "@tanstack/react-query";

import { apiErrorStatus } from "@/lib/api/common";
import { fetchMeetingDetail, meetingKeys } from "@/lib/api/meetings";

/** Retry network and server errors; a 4xx answer will not change. */
export function retryUnlessClientError(failureCount: number, error: unknown): boolean {
  const status = apiErrorStatus(error);
  if (status !== undefined && status < 500) return false;
  return failureCount < 2;
}

/** GET /api/meetings/<id>/?at=: title, host, invitees and times of one occurrence. */
export function useMeetingDetail(meetingId: string, at: string | null) {
  return useQuery({
    queryKey: meetingKeys.detail(meetingId, at),
    queryFn: () => fetchMeetingDetail(meetingId, at),
    retry: retryUnlessClientError,
  });
}
