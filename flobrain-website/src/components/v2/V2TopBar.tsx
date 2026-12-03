"use client";

import { useQuery } from "@tanstack/react-query";
import { ShellImage } from "./ShellImage";
import { useEffect, useState, useSyncExternalStore } from "react";
import { getAccessToken } from "@/contexts/AuthContext";
import { api } from "@/lib/api";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] as const;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"] as const;

function subscribeToClock(onChange: () => void) {
  const id = window.setInterval(onChange, 15_000);
  return () => window.clearInterval(id);
}

/** "Sun, Nov 22, 2026 · 2:49 PM" — the portal header format. */
function readClock() {
  const now = new Date();
  let hours = now.getHours();
  const suffix = hours >= 12 ? "PM" : "AM";
  hours = hours % 12 || 12;
  const minutes = String(now.getMinutes()).padStart(2, "0");
  return `${WEEKDAYS[now.getDay()]}, ${MONTHS[now.getMonth()]} ${now.getDate()}, ${now.getFullYear()} · ${hours}:${minutes} ${suffix}`;
}

/** Empty on the server so the clock never causes a hydration mismatch. */
function useClockLabel() {
  return useSyncExternalStore(subscribeToClock, readClock, () => "");
}

function formatElapsed(ms: number) {
  const total = Math.floor(ms / 1000);
  const parts = [Math.floor(total / 3600), Math.floor((total % 3600) / 60), total % 60];
  return parts.map((part) => String(part).padStart(2, "0")).join(":");
}

/** Stopwatch for the top bar: play starts/resumes, pause holds, stop resets. */
function useStopwatch() {
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [banked, setBanked] = useState(0);
  const [now, setNow] = useState(0);

  useEffect(() => {
    if (startedAt === null) return;
    const id = window.setInterval(() => setNow(Date.now()), 250);
    return () => window.clearInterval(id);
  }, [startedAt]);

  const running = startedAt !== null;
  const elapsed = banked + (running ? Math.max(0, now - startedAt) : 0);

  return {
    running,
    elapsed,
    start() {
      if (running) return;
      const t = Date.now();
      setNow(t);
      setStartedAt(t);
    },
    pause() {
      if (!running) return;
      setBanked(banked + Math.max(0, Date.now() - startedAt));
      setStartedAt(null);
    },
    stop() {
      setStartedAt(null);
      setBanked(0);
    },
  };
}

type ProfileName = {
  fullName?: string | null;
  full_name?: string | null;
  username?: string | null;
  name?: string | null;
};

/** Header name from the signed-in profile. The portal frame shows a name when none is loaded. */
function displayName(profile: ProfileName | null | undefined) {
  const value = profile?.fullName || profile?.full_name || profile?.username || profile?.name;
  const trimmed = value?.trim();
  return trimmed || "Ceren Genc";
}

export function V2TopBar() {
  const clock = useClockLabel();
  const timer = useStopwatch();
  const { data: profile } = useQuery({
    queryKey: ["profile"],
    queryFn: async () => (await api.getProfile()).data ?? null,
    enabled: typeof window !== "undefined" && Boolean(getAccessToken()),
  });

  return (
    <header className="fb-v2-topbar">
      <div className="fb-v2-topbar-user">
        <p className="fb-v2-topbar-name">{displayName(profile)}</p>
        <p className="fb-v2-topbar-date">{clock}</p>
      </div>

      <form
        role="search"
        className="fb-v2-portal-search"
        onSubmit={(event) => event.preventDefault()}
      >
        <ShellImage
          className="fb-v2-portal-search-field"
          src="/v2/shell/search-field.svg"
          width={617.74}
          height={41}
          style={{ width: "calc(100% + 1px)", height: 41 }}
        />
        <ShellImage
          className="fb-v2-portal-search-icon"
          src="/v2/shell/search-icon.svg"
          width={14.8159}
          height={13.6}
        />
        <ShellImage
          className="fb-v2-portal-search-handle"
          src="/v2/shell/search-handle.svg"
          width={7.10662}
          height={6.60001}
        />
        <input
          type="text"
          className="fb-v2-portal-search-input"
          placeholder="Search the portal…"
          aria-label="Search the portal"
          autoComplete="off"
        />
      </form>

      <div className="fb-v2-timer" role="group" aria-label="Timer">
        <button
          type="button"
          className="fb-v2-timer-btn fb-v2-timer-btn-play"
          aria-label="Start timer"
          aria-pressed={timer.running}
          onClick={timer.start}
        >
          <ShellImage className="fb-v2-timer-bg" src="/v2/shell/timer-play-bg.svg" width={35.2423} height={30} />
          <ShellImage className="fb-v2-timer-play-glyph" src="/v2/shell/timer-play.svg" width={10.9119} height={17} />
        </button>
        <button type="button" className="fb-v2-timer-btn fb-v2-timer-btn-pause" aria-label="Pause timer" onClick={timer.pause}>
          <ShellImage className="fb-v2-timer-bg" src="/v2/shell/timer-btn-bg.svg" width={36.2423} height={31} />
          <ShellImage className="fb-v2-timer-pause-bar fb-v2-icon" src="/v2/shell/timer-pause.svg" width={4.40529} height={16} />
          <ShellImage
            className="fb-v2-timer-pause-bar fb-v2-timer-pause-bar-2 fb-v2-icon"
            src="/v2/shell/timer-pause.svg"
            width={4.40529}
            height={16}
          />
        </button>
        <button type="button" className="fb-v2-timer-btn fb-v2-timer-btn-stop" aria-label="Stop timer" onClick={timer.stop}>
          <ShellImage className="fb-v2-timer-bg" src="/v2/shell/timer-btn-bg.svg" width={36.2423} height={31} />
          <ShellImage className="fb-v2-timer-stop-glyph fb-v2-icon" src="/v2/shell/timer-stop.svg" width={13.2159} height={16} />
        </button>
        <span className="fb-v2-timer-display" role="timer" aria-live="off">
          {formatElapsed(timer.elapsed)}
        </span>
      </div>
    </header>
  );
}
