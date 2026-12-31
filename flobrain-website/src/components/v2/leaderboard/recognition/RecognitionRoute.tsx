"use client";

import { useQuery } from "@tanstack/react-query";

import { ErrorBlock, LoadingBlock } from "@/components/v2/leadership/dashboard/QueryStates";
import { fetchRecognitions, rewardsKeys } from "@/lib/api/rewards";

import { LeaderboardView } from "../LeaderboardView";
import { RecognitionScreen } from "./RecognitionScreen";

/** Loads the wall (GET /api/recognitions/) for RecognitionScreen. */
export function RecognitionRoute() {
  const query = useQuery({ queryKey: rewardsKeys.recognitions, queryFn: fetchRecognitions });

  if (query.data) return <RecognitionScreen data={query.data} />;
  return (
    <LeaderboardView title="Recognition">
      {query.isError ? (
        <ErrorBlock
          error={query.error}
          onRetry={() => void query.refetch()}
          noPermission={{ title: "No access", description: "You can't see recognitions." }}
        />
      ) : (
        <LoadingBlock label="Loading recognitions" />
      )}
    </LeaderboardView>
  );
}
