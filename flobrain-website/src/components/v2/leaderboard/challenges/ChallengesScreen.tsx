"use client";

import { useMemo, useState } from "react";

import { LeaderboardView } from "../LeaderboardView";
import { FilterPills, SectionHead, type FilterOption } from "../primitives";
import type { Challenge, ChallengesData, ChallengeStatus } from "../types";
import { ChallengeCard } from "./ChallengeCard";
import { ComingNextPanel } from "./ComingNextPanel";
import { CompletedPanel } from "./CompletedPanel";

type ChallengeFilter = Extract<ChallengeStatus, "active" | "completed" | "upcoming">;

const EMPTY_MESSAGE: Record<ChallengeFilter, string> = {
  active: "No active challenges right now.",
  completed: "No challenges completed yet this term.",
  upcoming: "No new challenges are scheduled yet.",
};

const LIST_LABEL: Record<ChallengeFilter, string> = {
  active: "Active challenges",
  completed: "Completed challenges",
  upcoming: "Upcoming challenges",
};

function byStatus(challenges: readonly Challenge[], status: ChallengeStatus) {
  return challenges.filter((challenge) => challenge.status === status);
}

/** /leaderboard/challenges */
export function ChallengesScreen({ data }: { data: ChallengesData }) {
  const [filter, setFilter] = useState<ChallengeFilter>("active");

  const groups = useMemo(
    () => ({
      active: byStatus(data.challenges, "active"),
      completed: byStatus(data.challenges, "completed"),
      upcoming: byStatus(data.challenges, "upcoming"),
      missed: byStatus(data.challenges, "missed"),
    }),
    [data.challenges]
  );

  const options: FilterOption<ChallengeFilter>[] = [
    { value: "active", label: "Active", count: groups.active.length },
    { value: "completed", label: "Completed", count: groups.completed.length },
    { value: "upcoming", label: "Coming next", count: groups.upcoming.length },
  ];

  const visible = groups[filter];
  const stillPossible = groups.active.reduce((sum, challenge) => sum + challenge.bonusPoints, 0);

  return (
    <LeaderboardView title="Challenges">
      <section className="lb-panel fb-v2-lb-main-panel" aria-labelledby="challenges-active">
        <SectionHead
          id="challenges-active"
          title="Active Challenges"
          meta="bonus points on top of normal task points"
        />
        <FilterPills
          label="Filter challenges"
          options={options}
          value={filter}
          onChange={setFilter}
        />
        {visible.length === 0 ? (
          <p className="fb-v2-lb-empty">{EMPTY_MESSAGE[filter]}</p>
        ) : (
          <ul className="fb-v2-lb-challenge-list" aria-label={LIST_LABEL[filter]}>
            {visible.map((challenge) => (
              <li key={challenge.id}>
                <ChallengeCard challenge={challenge} asOf={data.asOf} />
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="fb-v2-lb-side">
        <CompletedPanel
          completed={groups.completed}
          missedCount={groups.missed.length}
          stillPossible={stillPossible}
        />
        <ComingNextPanel upcoming={groups.upcoming} />
      </div>
    </LeaderboardView>
  );
}
