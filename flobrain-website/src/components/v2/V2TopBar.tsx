"use client";

import { useQuery } from "@tanstack/react-query";
import { Pause, Play, Search, Square } from "lucide-react";
import { useEffect, useState, useSyncExternalStore } from "react";
import { getAccessToken } from "@/contexts/AuthContext";
import { api } from "@/lib/api";

const dateFormatter = new Intl.DateTimeFormat("en-US", {
  weekday: "short",
  month: "short",
  day: "numeric",
  year: "numeric",
});
const timeFormatter = new Intl.DateTimeFormat("en-US", { hour: "numeric", minute: "2-digit" });

function subscribeToClock(onChange: () => void) {
  const id = window.setInterval(onChange, 15_000);
  return () => window.clearInterval(id);
}

function readClock() {
  const now = new Date();
  return `${dateFormatter.format(now)} · ${timeFormatter.format(now)}`;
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
        {profile?.fullName ? <p className="fb-v2-topbar-name">{profile.fullName}</p> : null}
        <p className="fb-v2-topbar-date">{clock}</p>
      </div>

      <form
        role="search"
        className="fb-v2-portal-search"
        onSubmit={(event) => event.preventDefault()}
      >
        <Search size={16} aria-hidden="true" className="fb-v2-portal-search-icon" />
        <input
          type="text"
          className="fb-v2-portal-search-input"
          placeholder="Search the portal..."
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
          <Play size={14} fill="currentColor" aria-hidden="true" />
        </button>
        <button
          type="button"
          className="fb-v2-timer-btn"
          aria-label="Pause timer"
          onClick={timer.pause}
        >
          <Pause size={14} fill="currentColor" aria-hidden="true" />
        </button>
        <button type="button" className="fb-v2-timer-btn" aria-label="Stop timer" onClick={timer.stop}>
          <Square size={12} fill="currentColor" aria-hidden="true" />
        </button>
        <span className="fb-v2-timer-display" role="timer" aria-live="off">
          {formatElapsed(timer.elapsed)}
        </span>
      </div>
    </header>
  );
}
