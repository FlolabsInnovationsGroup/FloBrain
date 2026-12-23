import { daysBetween, formatDaysAgo } from "../format";
import { InitialAvatar } from "../primitives";
import type { Recognition, RecognitionCategory } from "../types";

export const RECOGNITION_CATEGORY_LABEL: Record<RecognitionCategory, string> = {
  "team-impact": "Team impact",
  guidance: "Guidance",
  availability: "Availability",
  motivation: "Motivation",
};

/** One nomination on the wall. Recognitions about the current user are highlighted. */
export function RecognitionCard({ recognition, asOf }: { recognition: Recognition; asOf: string }) {
  const { id, recipient, title, message, nominatedBy, category, date } = recognition;
  const nameId = `recognition-${id}`;

  return (
    <article
      className="fb-v2-lb-recognition"
      data-highlighted={recipient.isYou ? "true" : undefined}
      aria-labelledby={nameId}
    >
      <header className="fb-v2-lb-recognition-head">
        <InitialAvatar initials={recipient.initials} tone={recipient.tone} size={28} />
        <div className="fb-v2-lb-recognition-who">
          <h4 id={nameId} className="fb-v2-lb-recognition-name">
            {recipient.name}
            {recipient.isYou ? <span className="lb-visually-hidden"> (you)</span> : null}
          </h4>
          <p className="fb-v2-lb-recognition-title">{title}</p>
        </div>
        <time className="fb-v2-lb-recognition-date" dateTime={date}>
          {formatDaysAgo(daysBetween(date, asOf))}
        </time>
      </header>
      <p className="fb-v2-lb-recognition-message">{message}</p>
      <footer className="fb-v2-lb-recognition-foot">
        <span>Nominated by {nominatedBy}</span>
        <span className="fb-v2-lb-tag">{RECOGNITION_CATEGORY_LABEL[category]}</span>
      </footer>
    </article>
  );
}
