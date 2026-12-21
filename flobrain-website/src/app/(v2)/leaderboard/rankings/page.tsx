import type { Metadata } from "next";

import { RankingsView } from "@/components/v2/leaderboard/RankingsView";
import { LEADERBOARD_OVERVIEW_DATA } from "@/components/v2/leaderboard/mockData";
import { LeaderboardTabs } from "@/components/v2/leaderboard/LeaderboardTabs";
import "@/components/v2/leaderboard/leaderboard.css";

export const metadata: Metadata = {
  title: "Rankings",
};

export default function LeaderboardRankingsPage() {
  return (
    <main className="fb-v2-leaderboard" aria-labelledby="lb-rankings-title">
      <div className="lb-inner">
        <LeaderboardTabs />
        <div className="lb-frame lb-frame-view lb-frame-rankings">
          <RankingsView data={LEADERBOARD_OVERVIEW_DATA.rankings} />
        </div>
      </div>
    </main>
  );
}
