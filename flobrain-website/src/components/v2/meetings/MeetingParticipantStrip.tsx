import type { ReactNode } from "react";
import { MicIcon, MutedMicIcon, PersonOutlineIcon } from "./MeetingIcons";

/** Tiles the row was designed for; more people scroll sideways. */
export const STRIP_TILES = 5;

export type ParticipantTile = {
  id: string;
  name: string;
  initials: string;
  muted: boolean;
  /** The camera picture, or null to show initials. */
  video: ReactNode;
};

type MeetingParticipantStripProps = {
  /** People in the call. */
  tiles: readonly ParticipantTile[];
  /** Empty "Waiting..." places for people who haven't joined yet. */
  waitingCount: number;
};

export function MeetingParticipantStrip({ tiles, waitingCount }: MeetingParticipantStripProps) {
  const total = tiles.length + waitingCount;

  return (
    <div
      className="fb-meeting-participant-strip"
      role="group"
      aria-label="Participants"
      style={
        total > STRIP_TILES
          ? { gridTemplateColumns: `repeat(${total}, minmax(130px, 1fr))`, overflowX: "auto" }
          : undefined
      }
    >
      {tiles.map((tile) => (
        <div key={tile.id} className="fb-meeting-tile" role="group" aria-label={tile.name}>
          {tile.video ?? (
            <span className="fb-meeting-tile-person text-2xl font-semibold" aria-hidden="true">
              {tile.initials}
            </span>
          )}
          <span className="fb-meeting-tile-name">{tile.name}</span>
          <span
            className={`fb-meeting-tile-badge ${
              tile.muted ? "fb-meeting-tile-badge--muted" : "fb-meeting-tile-badge--unmuted"
            }`}
            role="img"
            aria-label={tile.muted ? "Muted" : "Microphone on"}
          >
            {tile.muted ? <MutedMicIcon size={10} /> : <MicIcon size={9} />}
          </span>
        </div>
      ))}
      {Array.from({ length: waitingCount }, (_, index) => (
        <div
          key={`waiting-${index}`}
          className="fb-meeting-tile fb-meeting-tile--waiting"
          role="group"
          aria-label="Waiting participant"
        >
          <span className="fb-meeting-tile-avatar-circle" aria-hidden="true">
            <PersonOutlineIcon size={23} strokeWidth={1.8} />
          </span>
          <span className="fb-meeting-tile-name fb-meeting-tile-name--waiting">Waiting...</span>
          <span className="fb-meeting-tile-badge fb-meeting-tile-badge--waiting" aria-hidden="true">
            <MutedMicIcon size={10} />
          </span>
        </div>
      ))}
    </div>
  );
}
