"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import { apiErrorMessage } from "@/lib/api/common";
import { fetchTaskReport, tasksKeys, type TaskReportQuery } from "@/lib/api/tasks";
import { formatTaskListDate } from "@/lib/taskDisplay";

import "./TaskViews.css";

type TaskReportSummaryProps = {
  query: TaskReportQuery;
  /** Where task links go, e.g. "/tasks" or "/leadership/tasks". */
  linkBase: string;
};

/**
 * GET /api/reports/tasks/: completed in the last 7 days, blocked tasks, and deadlines
 * in the next 14 days. Shown above the task lists.
 */
export function TaskReportSummary({ query, linkBase }: TaskReportSummaryProps) {
  const report = useQuery({
    queryKey: tasksKeys.report(query),
    queryFn: () => fetchTaskReport(query),
  });

  if (report.isLoading) {
    return (
      <p className="fb-v2-report-state" role="status">
        Loading task summary…
      </p>
    );
  }
  if (report.error || !report.data) {
    return (
      <p className="fb-v2-report-state" role="alert">
        {apiErrorMessage(report.error, "The task summary could not be loaded.")}
      </p>
    );
  }

  const { accomplishments, blockers, upcoming_deadlines: deadlines } = report.data;

  return (
    <section className="fb-v2-report" aria-label="Task summary">
      <div className="fb-v2-report-card">
        <h3 className="fb-v2-report-title">
          Completed this week <span className="fb-v2-board-count">{accomplishments.length}</span>
        </h3>
        {accomplishments.length === 0 ? (
          <p className="fb-v2-report-empty">Nothing completed in the last 7 days.</p>
        ) : (
          <ul className="fb-v2-report-list">
            {accomplishments.slice(0, 5).map((item) => (
              <li key={item.id}>
                <Link href={`${linkBase}/${item.id}`}>{item.title}</Link>
                {item.completed_by ? <span> · {item.completed_by}</span> : null}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="fb-v2-report-card" data-tone="blocked">
        <h3 className="fb-v2-report-title">
          Blockers <span className="fb-v2-board-count">{blockers.length}</span>
        </h3>
        {blockers.length === 0 ? (
          <p className="fb-v2-report-empty">No blocked tasks.</p>
        ) : (
          <ul className="fb-v2-report-list">
            {blockers.slice(0, 5).map((item) => (
              <li key={item.id}>
                <Link href={`${linkBase}/${item.id}`}>{item.title}</Link>
                <span> · {item.assigned_to ?? "Unassigned"}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="fb-v2-report-card">
        <h3 className="fb-v2-report-title">
          Due in 14 days <span className="fb-v2-board-count">{deadlines.length}</span>
        </h3>
        {deadlines.length === 0 ? (
          <p className="fb-v2-report-empty">No upcoming deadlines.</p>
        ) : (
          <ul className="fb-v2-report-list">
            {deadlines.slice(0, 5).map((item) => (
              <li key={item.id}>
                <Link href={`${linkBase}/${item.id}`}>{item.title}</Link>
                <span> · {formatTaskListDate(item.due_date)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
