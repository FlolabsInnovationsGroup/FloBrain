"use client";

import { createAudioAnalyser, type LocalAudioTrack } from "livekit-client";
import { useEffect, useState } from "react";

export const MIC_LEVEL_SEGMENTS = 20;
const SAMPLE_MS = 100;

/** Live microphone level. Empty while there is no track (muted, blocked or starting). */
export function MicLevelMeter({ track }: { track: LocalAudioTrack | null }) {
  const [level, setLevel] = useState(0);

  useEffect(() => {
    if (!track) return;
    let analyser: ReturnType<typeof createAudioAnalyser>;
    try {
      // Cloned so closing the meter never touches the track itself.
      analyser = createAudioAnalyser(track, { cloneTrack: true });
    } catch {
      return; // No Web Audio: the meter stays empty.
    }
    const timer = window.setInterval(() => {
      const volume = Math.min(1, analyser.calculateVolume());
      setLevel(Math.round(volume * MIC_LEVEL_SEGMENTS));
    }, SAMPLE_MS);
    return () => {
      window.clearInterval(timer);
      void analyser.cleanup();
      setLevel(0);
    };
  }, [track]);

  return (
    <div
      className="fb-meeting-lobby-meter"
      role="meter"
      aria-label="Microphone level"
      aria-valuemin={0}
      aria-valuemax={MIC_LEVEL_SEGMENTS}
      aria-valuenow={level}
      aria-valuetext={track ? `Level ${level} of ${MIC_LEVEL_SEGMENTS}` : "No microphone input"}
      data-active={track ? "true" : undefined}
    >
      {Array.from({ length: MIC_LEVEL_SEGMENTS }, (_, index) => (
        <span
          key={index}
          className="fb-meeting-lobby-meter-bar"
          data-lit={index < level ? "true" : undefined}
        />
      ))}
    </div>
  );
}
