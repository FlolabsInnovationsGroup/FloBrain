import { formatActivityDate, formatDuration, formatTimeRange } from "../../activity-logs";
import type { ActivityLog } from "../../types";

const COLUMNS = ["Time", "User", "Activity Type", "Details", "Time Spent"] as const;

export function ActivityLogsTable({ logs }: { logs: readonly ActivityLog[] }) {
  return (
    <div
      className="fb-v2-activity-table-scroll"
      role="region"
      aria-label="Activity logs table, scrolls on small screens"
      tabIndex={0}
    >
      <table className="fb-v2-activity-table">
        <caption className="sr-only">Activity logs</caption>
        <colgroup>
          <col className="fb-v2-activity-col-time" />
          <col className="fb-v2-activity-col-user" />
          <col className="fb-v2-activity-col-type" />
          <col />
          <col className="fb-v2-activity-col-spent" />
        </colgroup>
        <thead>
          <tr>
            {COLUMNS.map((column) => (
              <th key={column} scope="col">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {logs.map((log) => (
            <tr key={log.id}>
              <td>
                <span className="fb-v2-activity-time">
                  {formatTimeRange(log.startedAt, log.endedAt)}
                </span>
                <time className="fb-v2-activity-secondary" dateTime={log.startedAt.toISOString()}>
                  {formatActivityDate(log.startedAt)}
                </time>
              </td>
              <td>
                <span className="fb-v2-activity-strong">{log.userName}</span>
                <span className="fb-v2-activity-secondary">({log.userRole})</span>
              </td>
              <td>{log.activityType}</td>
              <td>{log.description}</td>
              <td>{formatDuration(log.durationMinutes)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
