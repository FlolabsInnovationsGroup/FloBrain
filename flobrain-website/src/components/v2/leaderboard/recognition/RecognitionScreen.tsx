"use client";

import { useState } from "react";

import { LeaderboardView } from "../LeaderboardView";
import { FilterPills, SectionHead, type FilterOption } from "../primitives";
import type { Recognition, RecognitionData } from "../types";
import { AboutYouPanel } from "./AboutYouPanel";
import { MostRecognisedPanel } from "./MostRecognisedPanel";
import { RecognitionCard } from "./RecognitionCard";

type WallFilter = "everyone" | "team" | "me";

const WALL_OPTIONS: readonly FilterOption<WallFilter>[] = [
  { value: "everyone", label: "Everyone" },
  { value: "team", label: "My team" },
  { value: "me", label: "About me" },
];

const WALL_EMPTY: Record<WallFilter, string> = {
  everyone: "No recognitions yet. Be the first to nominate a teammate.",
  team: "No one on your team has been recognised yet.",
  me: "No recognitions about you yet this term.",
};

function matchesWall(recognition: Recognition, filter: WallFilter): boolean {
  if (filter === "team") return recognition.sameTeam;
  if (filter === "me") return Boolean(recognition.recipient.isYou);
  return true;
}

/** /leaderboard/recognition */
export function RecognitionScreen({ data }: { data: RecognitionData }) {
  const [filter, setFilter] = useState<WallFilter>("everyone");
  const visible = data.recognitions.filter((recognition) => matchesWall(recognition, filter));

  return (
    <LeaderboardView title="Recognition">
      <section className="lb-panel fb-v2-lb-main-panel" aria-labelledby="recognition-wall">
        <SectionHead
          id="recognition-wall"
          title="Peer Recognition Wall"
          meta="from teammates · newest first"
        />
        <FilterPills
          label="Filter recognitions"
          options={WALL_OPTIONS}
          value={filter}
          onChange={setFilter}
        />
        {visible.length === 0 ? (
          <p className="fb-v2-lb-empty">{WALL_EMPTY[filter]}</p>
        ) : (
          <ul className="fb-v2-lb-recognition-grid" aria-label="Recognitions">
            {visible.map((recognition) => (
              <li key={recognition.id}>
                <RecognitionCard recognition={recognition} asOf={data.asOf} />
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="fb-v2-lb-side">
        {/* TODO(api): open the nomination form once the endpoint exists. */}
        <AboutYouPanel you={data.you} />
        <MostRecognisedPanel leaders={data.mostRecognised} />
      </div>
    </LeaderboardView>
  );
}
