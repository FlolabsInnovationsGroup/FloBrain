import { Clock } from "lucide-react";

import { formatMinutes, formatTime, minutesBetween } from "./lobbyFormat";
import type { CurrentRoomMeeting, MeetingDetails, WaitingRoomInfo } from "./lobbyTypes";

function NowInRoom({ current, now }: { current: CurrentRoomMeeting; now: string }) {
  const scheduled = Math.max(1, minutesBetween(current.startedAt, current.scheduledEndAt));
  const elapsed = minutesBetween(current.startedAt, now);
  const overBy = minutesBetween(current.scheduledEndAt, now);
  const overtime = overBy > 0;
  const percent = Math.min(100, Math.max(0, Math.round((elapsed / scheduled) * 100)));
  const statusText = overtime
    ? `${formatMinutes(overBy)} over`
    : `${formatMinutes(-overBy)} left`;

  return (
    <div className="fb-meeting-lobby-status-col">
      <p className="fb-meeting-lobby-eyebrow">Now in this room</p>
      <p className="fb-meeting-lobby-status-title">{current.title}</p>
      <p className="fb-meeting-lobby-status-meta">
        Started {formatTime(current.startedAt)} · Scheduled to end {formatTime(current.scheduledEndAt)}
      </p>
      <div
        className="fb-meeting-lobby-progress"
        role="progressbar"
        aria-label={`${current.title} progress`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-valuetext={overtime ? `Running ${statusText}` : statusText}
        data-overtime={overtime ? "true" : undefined}
      >
        <span className="fb-meeting-lobby-progress-fill" style={{ width: `${percent}%` }} />
      </div>
      <p className="fb-meeting-lobby-status-flag" data-overtime={overtime ? "true" : undefined}>
        {statusText}
      </p>
    </div>
  );
}

/** "Now in this room" vs "Your meeting", plus who else is waiting. */
export function RoomStatusCard({
  meeting,
  waitingRoom,
}: {
  meeting: MeetingDetails;
  waitingRoom: WaitingRoomInfo;
}) {
  const { currentMeeting, participants, invitedCount, estimatedWaitMinutes, now } = waitingRoom;

  return (
    <section className="fb-meeting-lobby-status" aria-label="Room status">
      <div className="fb-meeting-lobby-status-grid">
        {currentMeeting ? <NowInRoom current={currentMeeting} now={now} /> : null}
        <div className="fb-meeting-lobby-status-col">
          <p className="fb-meeting-lobby-eyebrow">Your meeting</p>
          <p className="fb-meeting-lobby-status-title">{meeting.title}</p>
          <p className="fb-meeting-lobby-status-meta">
            Scheduled for {formatTime(meeting.startsAt)}
          </p>
          {currentMeeting ? (
            <p className="fb-meeting-lobby-wait">
              <Clock size={10} aria-hidden="true" />
              Estimated wait: ~{formatMinutes(estimatedWaitMinutes)}
            </p>
          ) : null}
        </div>
      </div>

      <div className="fb-meeting-lobby-waiting-list">
        <p className="fb-meeting-lobby-eyebrow">
          Waiting ({participants.length} of {invitedCount})
        </p>
        <div className="fb-meeting-lobby-waiting-people">
          <span className="fb-meeting-lobby-avatars" aria-hidden="true">
            {participants.map((person) => (
              <span key={person.id} className="fb-meeting-lobby-avatar">
                {person.initials}
              </span>
            ))}
          </span>
          <span className="fb-meeting-lobby-waiting-names">
            {participants.map((person) => (person.isYou ? "You" : person.name)).join(" · ")}
          </span>
        </div>
      </div>
    </section>
  );
}
