import type { MeetingRoomData, MeetingRoomState } from "./meetingTypes";
import { MicIcon, MutedMicIcon, PersonOutlineIcon } from "./MeetingIcons";

type MeetingParticipantStripProps = {
  state: MeetingRoomState;
  room: MeetingRoomData;
};

export function MeetingParticipantStrip({ state, room }: MeetingParticipantStripProps) {
  const isWaiting = state === "waiting";

  return (
    <div className="fb-meeting-participant-strip" aria-label="Participants">
      {room.participants.map((participant) =>
        isWaiting ? (
          <div
            key={participant.id}
            className="fb-meeting-tile fb-meeting-tile--waiting"
            aria-label="Waiting participant"
          >
            <span className="fb-meeting-tile-avatar-circle" aria-hidden="true">
              <PersonOutlineIcon size={23} strokeWidth={1.8} />
            </span>
            <span className="fb-meeting-tile-name fb-meeting-tile-name--waiting">Waiting...</span>
            <span
              className="fb-meeting-tile-badge fb-meeting-tile-badge--waiting"
              aria-hidden="true"
            >
              <MutedMicIcon size={10} />
            </span>
          </div>
        ) : (
          <div key={participant.id} className="fb-meeting-tile" aria-label={participant.name}>
            <span className="fb-meeting-tile-person" aria-hidden="true">
              <PersonOutlineIcon size={55} strokeWidth={1.7} />
            </span>
            <span className="fb-meeting-tile-name">{participant.name}</span>
            <span
              className={`fb-meeting-tile-badge ${
                participant.muted
                  ? "fb-meeting-tile-badge--muted"
                  : "fb-meeting-tile-badge--unmuted"
              }`}
              aria-label={participant.muted ? "Muted" : "Microphone on"}
            >
              {participant.muted ? <MutedMicIcon size={10} /> : <MicIcon size={9} />}
            </span>
          </div>
        )
      )}
    </div>
  );
}
