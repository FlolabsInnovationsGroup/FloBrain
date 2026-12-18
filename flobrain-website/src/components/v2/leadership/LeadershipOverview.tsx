"use client";

import { useQuery } from "@tanstack/react-query";
import MetricCard from "@/components/v2/MetricCard";
import TeamOverview from "@/components/v2/TeamOverview";
import InternOverview from "@/components/v2/InternOverview";
import DeadlinesMilestones from "@/components/v2/DeadlinesMilestones";
import { fetchLeadershipSummary, leadershipKeys } from "@/lib/api/leadership";
import { ErrorBlock, LEAD_ONLY, LoadingBlock } from "./dashboard/QueryStates";
import {
  summaryInterns,
  summaryMetrics,
  summaryMilestones,
  summaryTeams,
} from "./dashboard/summaryView";

/** /leadership: KPIs and stacked overview tables from /api/leadership/summary/. */
export function LeadershipOverview() {
  const { data: summary, isPending, isError, error, refetch } = useQuery({
    queryKey: leadershipKeys.summary(),
    queryFn: () => fetchLeadershipSummary(),
  });

  if (isPending) {
    return (
      <div className="fb-v2-dashboard space-y-5">
        <LoadingBlock label="Loading leadership overview" />
      </div>
    );
  }

  if (isError || !summary) {
    return (
      <div className="fb-v2-dashboard space-y-5">
        <ErrorBlock error={error} onRetry={() => void refetch()} noPermission={LEAD_ONLY} />
      </div>
    );
  }

  return (
    <div className="fb-v2-dashboard space-y-5">
      {/* Metric boxes */}
      <div className="fb-v2-metrics">
        {summaryMetrics(summary).map((metric) => (
          <MetricCard
            key={metric.label}
            label={metric.label}
            value={metric.value}
            hint={metric.hint}
          />
        ))}
      </div>

      {/* Tables (default leaderboard view: stacked/column layout) */}
      <div className="space-y-5">
        <DeadlinesMilestones milestones={summaryMilestones(summary)} showViewAll />
        <TeamOverview teams={summaryTeams(summary)} showViewAll />
        <InternOverview interns={summaryInterns(summary)} showViewAll />
      </div>
    </div>
  );
}
