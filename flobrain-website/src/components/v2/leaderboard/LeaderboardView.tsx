import type { ReactNode } from "react";

import { LeaderboardTabs } from "./LeaderboardTabs";

// Supplies the --lb-* colours, tab styles and avatar tones shared with Overview.
import "./leaderboard.css";

/**
 * Frame for a Leaderboard view page (Challenges, Flo-Cash, Recognition):
 * the blue view tabs, then a bordered frame holding the page's two columns.
 */
export function LeaderboardView({
  title,
  columns = "main-side",
  children,
}: {
  title: string;
  /** "main-side": wide list + narrow side panels. "wallet": narrower list + wide grid. */
  columns?: "main-side" | "wallet";
  children: ReactNode;
}) {
  return (
    <div className="fb-v2-leaderboard">
      <div className="lb-inner">
        <LeaderboardTabs />
        <section className="lb-frame fb-v2-lb-view" aria-labelledby="lb-view-title">
          <h2 id="lb-view-title" className="lb-visually-hidden">
            {title}
          </h2>
          <div className="fb-v2-lb-columns" data-columns={columns}>
            {children}
          </div>
        </section>
      </div>
    </div>
  );
}
