"use client";

import { useEffect, useState } from "react";

export const MIC_LEVEL_SEGMENTS = 20;
/** Level shown when motion is reduced, matching the design's resting state. */
const RESTING_LEVEL = 9;

function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

/**
 * Simulated microphone level. No audio is read: while `active` the bars drift
 * between plausible speaking levels; when muted they stay empty.
 */
export function MicLevelMeter({ active }: { active: boolean }) {
  const [level, setLevel] = useState(RESTING_LEVEL);

  useEffect(() => {
    if (!active || prefersReducedMotion()) return;
    const timer = window.setInterval(() => {
      setLevel((previous) => {
        const next = previous + Math.round(Math.random() * 6 - 3);
        return Math.min(MIC_LEVEL_SEGMENTS - 4, Math.max(3, next));
      });
    }, 180);
    return () => window.clearInterval(timer);
  }, [active]);

  const shown = active ? level : 0;

  return (
    <div
      className="fb-meeting-lobby-meter"
      role="meter"
      aria-label="Microphone level"
      aria-valuemin={0}
      aria-valuemax={MIC_LEVEL_SEGMENTS}
      aria-valuenow={shown}
      aria-valuetext={active ? "Simulated input level" : "Microphone muted"}
      data-active={active ? "true" : undefined}
    >
      {Array.from({ length: MIC_LEVEL_SEGMENTS }, (_, index) => (
        <span
          key={index}
          className="fb-meeting-lobby-meter-bar"
          data-lit={index < shown ? "true" : undefined}
        />
      ))}
    </div>
  );
}
