import { Check } from "lucide-react";

import { formatShortDate, formatSigned } from "../format";
import { SectionHead } from "../primitives";
import type { Challenge } from "../types";

type CompletedPanelProps = {
  completed: readonly Challenge[];
  /** Challenges that ended without being finished; they count against the win rate. */
  missedCount: number;
  /** Bonus still available from active challenges. */
  stillPossible: number;
};

/** Right column, top: challenges finished this term and the term's totals. */
export function CompletedPanel({ completed, missedCount, stillPossible }: CompletedPanelProps) {
  const bonusEarned = completed.reduce((sum, challenge) => sum + challenge.bonusPoints, 0);
  const finished = completed.length + missedCount;

  return (
    <section className="lb-panel fb-v2-lb-side-panel" aria-labelledby="challenges-completed">
      <SectionHead id="challenges-completed" title="Completed" meta="this term" />

      {completed.length === 0 ? (
        <p className="fb-v2-lb-empty">No challenges completed yet this term.</p>
      ) : (
        <ul className="fb-v2-lb-rows">
          {completed.map((challenge) => (
            <li key={challenge.id} className="fb-v2-lb-row">
              <span className="fb-v2-lb-row-icon fb-v2-lb-row-icon--done" aria-hidden="true">
                <Check size={12} strokeWidth={3} />
              </span>
              <span className="fb-v2-lb-row-text">
                <span className="fb-v2-lb-row-title">{challenge.title}</span>
                {challenge.completedOn ? (
                  <span className="fb-v2-lb-row-sub">
                    Completed {formatShortDate(challenge.completedOn)}
                  </span>
                ) : null}
              </span>
              <span className="fb-v2-lb-row-value fb-v2-lb-positive">
                {formatSigned(challenge.bonusPoints)}
              </span>
            </li>
          ))}
        </ul>
      )}

      <dl className="fb-v2-lb-stats">
        <div>
          <dt>Bonus earned</dt>
          <dd className="fb-v2-lb-positive">{formatSigned(bonusEarned)}</dd>
        </div>
        <div>
          <dt>Win rate</dt>
          <dd>
            {completed.length} of {finished}
          </dd>
        </div>
        <div>
          <dt>Still possible this month</dt>
          <dd>{formatSigned(stillPossible)}</dd>
        </div>
      </dl>
    </section>
  );
}
