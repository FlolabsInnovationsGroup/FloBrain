"use client";

import { useEffect, useState } from "react";

/** Seconds left before another code may be sent; `start()` begins a new wait. */
export function useResendCooldown(seconds = 60) {
  const [left, setLeft] = useState(0);

  useEffect(() => {
    if (left <= 0) return;
    const timer = setTimeout(() => setLeft((value) => value - 1), 1000);
    return () => clearTimeout(timer);
  }, [left]);

  return { left, start: (wait: number = seconds) => setLeft(Math.max(0, Math.ceil(wait))) };
}

/** Seconds from the backend's "Please wait N seconds" message, if any. */
export function waitFromMessage(message: string | undefined | null): number | null {
  const match = message?.match(/wait (\d+) seconds/);
  return match ? Number(match[1]) : null;
}
