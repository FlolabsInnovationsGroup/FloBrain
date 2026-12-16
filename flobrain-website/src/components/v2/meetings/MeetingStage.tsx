import type { MeetingRoomData, MeetingRoomState } from "./meetingTypes";
import { PersonOutlineIcon } from "./MeetingIcons";

type MeetingStageProps = {
  state: MeetingRoomState;
  room: MeetingRoomData;
};

export function MeetingStage({ state, room }: MeetingStageProps) {
  if (state === "waiting") {
    return (
      <section className="fb-meeting-stage fb-meeting-stage--waiting" aria-label="Meeting stage">
        <div className="fb-meeting-waiting-avatar" aria-hidden="true">
          <PersonOutlineIcon size={62} strokeWidth={1.6} />
        </div>
        <h2 className="fb-meeting-waiting-title">Waiting for participants to join</h2>
        <p className="fb-meeting-waiting-subtitle">
          The meeting is scheduled for {room.scheduledTimeLabel}. People will appear here as they
          join.
        </p>
      </section>
    );
  }

  return (
    <section className="fb-meeting-stage fb-meeting-stage--active" aria-label="Meeting stage">
      <div className="fb-meeting-speaker-pill">{room.speakerName}</div>
      <div className="fb-meeting-speaker-avatar" aria-hidden="true">
        <svg viewBox="0 0 334 454" width="334" height="454" aria-hidden="true" focusable="false">
          <circle cx="167" cy="76" r="76" fill="#b4b4b4" />
          <circle cx="167" cy="396" r="167" fill="#b4b4b4" />
        </svg>
      </div>
    </section>
  );
}
