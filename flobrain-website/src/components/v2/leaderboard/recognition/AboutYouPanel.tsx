import { Plus } from "lucide-react";

import { formatFloCash } from "../format";
import type { RecognitionData } from "../types";

/** Right column, top: the current user's recognition totals and the Nominate action. */
export function AboutYouPanel({
  you,
  onNominate,
}: {
  you: RecognitionData["you"];
  onNominate?: () => void;
}) {
  const { receivedThisTerm, nominationsSent, floCashEarned, nominationsLeftThisWeek } = you;
  const limitReached = nominationsLeftThisWeek === 0;

  return (
    <section className="lb-panel fb-v2-lb-side-panel" aria-labelledby="recognition-about-you">
      <header className="lb-panel-head">
        <h3 id="recognition-about-you" className="lb-section-title">
          About You
        </h3>
      </header>

      <p className="fb-v2-lb-about-received">
        <span className="fb-v2-lb-about-count">{receivedThisTerm}</span>
        <span className="fb-v2-lb-about-caption">
          {receivedThisTerm === 1 ? "recognition" : "recognitions"} received this term
        </span>
      </p>
      <p className="fb-v2-lb-about-row">
        <span>
          {nominationsSent} {nominationsSent === 1 ? "nomination" : "nominations"} sent
        </span>
        <span className="fb-v2-lb-positive">
          {formatFloCash(floCashEarned, { signed: true })} earned
        </span>
      </p>

      <button
        type="button"
        className="fb-v2-lb-nominate"
        disabled={limitReached}
        title={limitReached ? "You have used all your nominations for this week" : undefined}
        onClick={onNominate}
      >
        <Plus size={12} strokeWidth={3} aria-hidden="true" />
        Nominate a Teammate
      </button>
    </section>
  );
}
