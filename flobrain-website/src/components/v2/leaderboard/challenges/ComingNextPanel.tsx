import { Lock } from "lucide-react";

import { formatMonthYear, formatSigned } from "../format";
import { SectionHead } from "../primitives";
import type { Challenge } from "../types";

/** Right column, bottom: locked challenges that open later. */
export function ComingNextPanel({ upcoming }: { upcoming: readonly Challenge[] }) {
  const firstStart = upcoming
    .map((challenge) => challenge.startsOn)
    .filter((date): date is string => Boolean(date))
    .sort()[0];

  return (
    <section
      className="lb-panel fb-v2-lb-side-panel fb-v2-lb-side-panel--grow"
      aria-labelledby="challenges-coming-next"
    >
      <SectionHead
        id="challenges-coming-next"
        title="Coming Next"
        meta={firstStart ? `starts ${formatMonthYear(firstStart)}` : ""}
      />

      {upcoming.length === 0 ? (
        <p className="fb-v2-lb-empty">No new challenges are scheduled yet.</p>
      ) : (
        <ul className="fb-v2-lb-rows">
          {upcoming.map((challenge) => (
            <li key={challenge.id} className="fb-v2-lb-row fb-v2-lb-row--locked">
              <Lock size={16} className="fb-v2-lb-row-lock" aria-hidden="true" />
              <span className="fb-v2-lb-row-text">
                <span className="fb-v2-lb-row-title">
                  {challenge.title}
                  <span className="lb-visually-hidden"> (locked)</span>
                </span>
                <span className="fb-v2-lb-row-sub">{challenge.description}</span>
              </span>
              <span className="fb-v2-lb-row-value">{formatSigned(challenge.bonusPoints)}</span>
            </li>
          ))}
        </ul>
      )}

      <p className="fb-v2-lb-footnote">You&apos;ll get a notification when these open.</p>
    </section>
  );
}
