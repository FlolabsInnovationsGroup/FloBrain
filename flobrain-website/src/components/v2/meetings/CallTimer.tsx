"use client";

import { useEffect, useState } from "react";

import { RecordStatusIcon } from "./MeetingIcons";

/** 3725000 → "01:02:05" */
export function formatElapsed(milliseconds: number): string {
  const seconds = Math.max(0, Math.floor(milliseconds / 1000));
  return [Math.floor(seconds / 3600), Math.floor((seconds % 3600) / 60), seconds % 60]
    .map((part) => String(part).padStart(2, "0"))
    .join(":");
}

/** Time since the call started. */
export function CallTimer({ startedAt }: { startedAt: number }) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const label = formatElapsed(now - startedAt);
  return (
    <div className="fb-meeting-timer" role="timer" aria-label={`Elapsed time ${label}`}>
      <RecordStatusIcon size={20} />
      <span>{label}</span>
    </div>
  );
}
