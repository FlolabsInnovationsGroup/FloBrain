"use client";

import { notFound, useRouter } from "next/navigation";
import { useEffect } from "react";

import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import { MeetingPageMessage } from "./CallNotice";
import { meetingPath } from "./meetingPaths";
import "./meetings.css";

/** Loading, sign-in, not-found and retry states shared by the join and room pages. */
export function MeetingLoadState({
  meetingId,
  at,
  error,
  onRetry,
}: {
  meetingId: string;
  at: string | null;
  error: unknown;
  onRetry: () => void;
}) {
  const router = useRouter();
  const status = apiErrorStatus(error);

  useEffect(() => {
    if (status === 401) {
      router.replace(`/signin?redirect=${encodeURIComponent(meetingPath(meetingId, at, "join"))}`);
    }
  }, [status, router, meetingId, at]);

  if (status === 404) notFound();

  if (!error || status === 401) {
    return (
      <MeetingPageMessage>
        <p role="status">{error ? "Taking you to sign in…" : "Loading meeting…"}</p>
      </MeetingPageMessage>
    );
  }
  return (
    <MeetingPageMessage>
      <p role="alert">{apiErrorMessage(error, "We couldn't load this meeting.")}</p>
      <button type="button" className="fb-meeting-leave-btn" onClick={onRetry}>
        Try again
      </button>
    </MeetingPageMessage>
  );
}
