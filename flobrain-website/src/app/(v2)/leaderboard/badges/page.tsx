import type { Metadata } from "next";

import { BadgesView } from "@/components/v2/leaderboard/BadgesView";
import { LEADERBOARD_OVERVIEW_DATA } from "@/components/v2/leaderboard/mockData";
import { LeaderboardTabs } from "@/components/v2/leaderboard/LeaderboardTabs";
import "@/components/v2/leaderboard/leaderboard.css";

export const metadata: Metadata = {
  title: "Badges",
};

export default function LeaderboardBadgesPage() {
  return (
    <main className="fb-v2-leaderboard" aria-labelledby="lb-badges-view-title">
      <div className="lb-inner">
        <LeaderboardTabs />
        <div className="lb-frame lb-frame-view lb-frame-badges">
          <BadgesView data={LEADERBOARD_OVERVIEW_DATA.badges} />
        </div>
      </div>
    </main>
  );
}
