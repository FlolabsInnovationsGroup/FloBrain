"use client";

import { useCallback, useEffect, useRef } from "react";

/** Re-announce "still typing" at most this often (the server also throttles at 2 s). */
export const TYPING_SEND_INTERVAL_MS = 2_500;
/** Send "stopped typing" after this long without a keystroke. */
export const TYPING_IDLE_MS = 3_000;

/**
 * Turns keystrokes into throttled typing start/stop signals.
 *
 * `send(true)` goes out on the first keystroke and then at most every
 * TYPING_SEND_INTERVAL_MS while typing continues; `send(false)` after
 * TYPING_IDLE_MS idle, when `stop()` is called (e.g. on send), or on unmount.
 */
export function useTypingNotifier(send: (active: boolean) => boolean) {
  const sendRef = useRef(send);
  const lastSentRef = useRef<number | null>(null);
  const idleRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    sendRef.current = send;
  }, [send]);

  const stop = useCallback(() => {
    if (idleRef.current !== null) clearTimeout(idleRef.current);
    idleRef.current = null;
    if (lastSentRef.current === null) return;
    lastSentRef.current = null;
    sendRef.current(false);
  }, []);

  const onInput = useCallback(() => {
    const now = Date.now();
    const last = lastSentRef.current;
    if (last === null || now - last >= TYPING_SEND_INTERVAL_MS) {
      // Only remember it if it went out, so a reconnect retries next keystroke.
      if (sendRef.current(true)) lastSentRef.current = now;
    }
    if (idleRef.current !== null) clearTimeout(idleRef.current);
    idleRef.current = setTimeout(stop, TYPING_IDLE_MS);
  }, [stop]);

  useEffect(() => stop, [stop]);

  return { onInput, stop };
}
