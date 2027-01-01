import type { ReactNode } from "react";
import { MutedMicIcon, PersonOutlineIcon } from "./MeetingIcons";

/** The large tile: the active speaker, or a shared screen. */
export type StageTile = {
  label: string;
  initials: string;
  muted: boolean;
  /** Camera or screen picture, or null to show initials. */
  video: ReactNode;
};

type MeetingStageProps = {
  /** Null shows the "Waiting for participants to join" view. */
  tile: StageTile | null;
  scheduledTimeLabel: string;
};

export function MeetingStage({ tile, scheduledTimeLabel }: MeetingStageProps) {
  if (!tile) {
    return (
      <section className="fb-meeting-stage fb-meeting-stage--waiting" aria-label="Meeting stage">
        <div className="fb-meeting-waiting-avatar" aria-hidden="true">
          <PersonOutlineIcon size={62} strokeWidth={1.6} />
        </div>
        <h2 className="fb-meeting-waiting-title">Waiting for participants to join</h2>
        <p className="fb-meeting-waiting-subtitle">
          The meeting is scheduled for {scheduledTimeLabel}. People will appear here as they join.
        </p>
      </section>
    );
  }

  return (
    <section className="fb-meeting-stage fb-meeting-stage--active" aria-label="Meeting stage">
      <div className="absolute inset-0" role="group" aria-label={tile.label}>
        {tile.video ?? (
          <span className="fb-meeting-tile-person text-8xl font-semibold" aria-hidden="true">
            {tile.initials}
          </span>
        )}
        <div className="fb-meeting-speaker-pill gap-2">
          {tile.label}
          {tile.muted ? (
            <span role="img" aria-label="Muted">
              <MutedMicIcon size={13} />
            </span>
          ) : null}
        </div>
      </div>
    </section>
  );
}
