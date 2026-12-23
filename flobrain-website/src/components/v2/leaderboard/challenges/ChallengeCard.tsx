import { CircleCheck, Lock } from "lucide-react";

import {
  daysBetween,
  formatDaysLeft,
  formatShortDate,
  formatSigned,
  formatWeekdayDate,
  percentOf,
} from "../format";
import { ProgressBar } from "../primitives";
import type { Challenge } from "../types";

/** One challenge: goal, bonus, progress and deadline. Works for active, completed and upcoming. */
export function ChallengeCard({ challenge, asOf }: { challenge: Challenge; asOf: string }) {
  const { id, title, description, bonusPoints, status, current, target, note } = challenge;
  const percent = percentOf(current, target);
  const titleId = `challenge-${id}`;

  return (
    <article className="fb-v2-lb-challenge" data-status={status} aria-labelledby={titleId}>
      <div className="fb-v2-lb-challenge-head">
        <div className="fb-v2-lb-challenge-text">
          <h4 id={titleId} className="fb-v2-lb-challenge-title">
            {title}
          </h4>
          <p className="fb-v2-lb-challenge-desc">{description}</p>
        </div>
        <p className="fb-v2-lb-challenge-bonus">
          <span className="fb-v2-lb-challenge-points">{formatSigned(bonusPoints)}</span>
          <span className="fb-v2-lb-challenge-unit">bonus points</span>
        </p>
      </div>

      <div className="fb-v2-lb-challenge-progress">
        <ProgressBar
          percent={percent}
          label={`${title} progress`}
          valueText={`${current} of ${target}, ${percent}%`}
          className="fb-v2-lb-challenge-bar"
        />
        <span className="fb-v2-lb-challenge-count" aria-hidden="true">
          {current} of {target}
        </span>
        <span className="fb-v2-lb-challenge-percent" aria-hidden="true">
          {percent}%
        </span>
      </div>

      <div className="fb-v2-lb-challenge-foot">
        <ChallengeTiming challenge={challenge} asOf={asOf} />
        {note ? <p className="fb-v2-lb-challenge-note">{note}</p> : null}
      </div>
    </article>
  );
}

function ChallengeTiming({ challenge, asOf }: { challenge: Challenge; asOf: string }) {
  const { status, endsOn, completedOn, startsOn } = challenge;

  if (status === "completed" && completedOn) {
    return (
      <p className="fb-v2-lb-challenge-when">
        <CircleCheck size={12} aria-hidden="true" className="fb-v2-lb-icon-success" />
        Completed {formatShortDate(completedOn)}
      </p>
    );
  }

  if (status === "upcoming" && startsOn) {
    return (
      <p className="fb-v2-lb-challenge-when">
        <Lock size={12} aria-hidden="true" />
        Opens {formatWeekdayDate(startsOn)}
      </p>
    );
  }

  if (endsOn) {
    return (
      <p className="fb-v2-lb-challenge-when">
        Ends {formatWeekdayDate(endsOn)}
        <span className="fb-v2-lb-challenge-left">
          <span aria-hidden="true"> · </span>
          {formatDaysLeft(daysBetween(asOf, endsOn))}
        </span>
      </p>
    );
  }

  return null;
}
