import { InitialAvatar, ProgressBar, SectionHead } from "../primitives";
import type { RecognitionLeader } from "../types";

/** Right column, bottom: who was recognised most this month. Bars are relative to the top count. */
export function MostRecognisedPanel({ leaders }: { leaders: readonly RecognitionLeader[] }) {
  const top = Math.max(1, ...leaders.map((leader) => leader.count));

  return (
    <section
      className="lb-panel fb-v2-lb-side-panel fb-v2-lb-side-panel--grow"
      aria-labelledby="recognition-most"
    >
      <SectionHead id="recognition-most" title="Most Recognised" meta="this month" />

      {leaders.length === 0 ? (
        <p className="fb-v2-lb-empty">No recognitions yet this month.</p>
      ) : (
        <ol className="fb-v2-lb-leaders">
          {leaders.map((leader, index) => (
            <li key={leader.id} className="fb-v2-lb-leader">
              <span className="fb-v2-lb-leader-rank">{index + 1}</span>
              <InitialAvatar initials={leader.initials} tone={leader.tone} size={22} />
              <span className="fb-v2-lb-leader-name">{leader.name}</span>
              <ProgressBar
                percent={(leader.count / top) * 100}
                label={`${leader.name} recognitions`}
                valueText={`${leader.count} recognitions`}
                className="fb-v2-lb-leader-bar"
              />
              <span className="fb-v2-lb-leader-count" aria-hidden="true">
                {leader.count}
              </span>
            </li>
          ))}
        </ol>
      )}

      <p className="fb-v2-lb-footnote">Recognition is never turned into rank.</p>
    </section>
  );
}
