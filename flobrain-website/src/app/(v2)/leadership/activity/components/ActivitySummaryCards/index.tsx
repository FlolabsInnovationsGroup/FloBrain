import { formatSummaryValue } from "../../activity-logs";
import type { ActivitySummary } from "../../types";

type ActivitySummaryCardProps = {
  label: string;
  value: number;
  description: string;
};

export function ActivitySummaryCard({ label, value, description }: ActivitySummaryCardProps) {
  return (
    <article className="fb-v2-activity-card">
      <h3 className="fb-v2-activity-card-label">{label}</h3>
      <p className="fb-v2-activity-card-value">{formatSummaryValue(value)}</p>
      <p className="fb-v2-activity-card-desc">{description}</p>
    </article>
  );
}

export function ActivitySummaryCards({ summary }: { summary: ActivitySummary }) {
  return (
    <div className="fb-v2-activity-summary">
      <ActivitySummaryCard
        label="Total Activities"
        value={summary.totalActivities}
        description="All time activities"
      />
      <ActivitySummaryCard
        label="Today's Activities"
        value={summary.todaysActivities}
        description="Activities today"
      />
      <ActivitySummaryCard
        label="Users Active"
        value={summary.usersActiveToday}
        description="Active users today"
      />
    </div>
  );
}
