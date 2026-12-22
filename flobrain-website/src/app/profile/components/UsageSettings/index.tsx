"use client";

import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { cn } from "@/lib/utils";
import {
  fetchUsageQuota,
  fetchUsageRecords,
  fetchUsageSummary,
  quotaPercent,
  summaryChartData,
  USAGE_RECORDS_PAGE_SIZE,
  usageKeys,
  type UsagePeriodType,
} from "@/lib/api/usage";
import { formatIsoDate } from "@/lib/v2-api";
import { settingsBtnSecondary, settingsCardClass, settingsInputClass, settingsTextLabel, settingsTextMuted } from "../settings-styles";
import { SettingsError } from "../ConfirmButton";
import { apiErrorMessage } from "@/lib/api/common";

const numberFormat = new Intl.NumberFormat("en-US");

function QuotaMeter({ label, used, limit }: { label: string; used: number; limit: number | null }) {
  const percent = quotaPercent(used, limit);
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-sm">
        <span className="text-[var(--fb-brain-heading)]">{label}</span>
        <span className="text-[var(--fb-brain-text-muted)]">
          {numberFormat.format(used)} / {limit ? numberFormat.format(limit) : "Unlimited"}
        </span>
      </div>
      {percent !== null ? (
        <div
          className="h-2 overflow-hidden rounded-full bg-[var(--fb-brain-track)]"
          role="progressbar"
          aria-label={label}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={percent}
        >
          <div
            className="h-full rounded-full"
            style={{
              width: `${percent}%`,
              background: percent >= 90 ? "var(--fb-brain-error)" : "var(--fb-brain-btn)",
            }}
          />
        </div>
      ) : null}
    </div>
  );
}

/** Plan quota, usage chart and the latest requests. */
export default function UsageSettings() {
  const [period, setPeriod] = useState<UsagePeriodType>("daily");
  const quota = useQuery({ queryKey: usageKeys.quota, queryFn: fetchUsageQuota });
  const summary = useQuery({
    queryKey: usageKeys.summary(period, period === "daily" ? 30 : 12),
    queryFn: () => fetchUsageSummary(period, period === "daily" ? 30 : 12),
  });
  const [recordsPage, setRecordsPage] = useState(1);
  const records = useQuery({
    queryKey: usageKeys.records(recordsPage, USAGE_RECORDS_PAGE_SIZE),
    queryFn: () => fetchUsageRecords(recordsPage, USAGE_RECORDS_PAGE_SIZE),
    placeholderData: keepPreviousData,
  });
  const recordsMeta = records.data?.pagination;
  const chartData = summaryChartData(summary.data ?? []);

  return (
    <div className="space-y-6">
      <section aria-labelledby="usage-quota" className={cn(settingsCardClass, "space-y-3")}>
        <h3 id="usage-quota" className={settingsTextLabel}>
          This period
        </h3>
        {quota.isPending ? (
          <p className={settingsTextMuted}>Loading quota…</p>
        ) : quota.isError ? (
          <SettingsError>{apiErrorMessage(quota.error, "Couldn't load your quota.")}</SettingsError>
        ) : quota.data === null ? (
          <p className={settingsTextMuted}>No usage plan is set up for your account yet.</p>
        ) : (
          <>
            <p className={settingsTextMuted}>
              Plan: <span className="text-[var(--fb-brain-heading)]">{quota.data.plan_id}</span> · resets{" "}
              {formatIsoDate(quota.data.period_reset_at.slice(0, 10))}
            </p>
            <QuotaMeter label="Tokens" used={quota.data.tokens_used_this_period} limit={quota.data.monthly_token_limit} />
            <QuotaMeter label="Requests" used={quota.data.requests_used_this_period} limit={quota.data.monthly_request_limit} />
          </>
        )}
      </section>

      <section aria-labelledby="usage-chart" className={cn(settingsCardClass, "space-y-3")}>
        <div className="flex items-center justify-between gap-3">
          <h3 id="usage-chart" className={settingsTextLabel}>
            Token usage
          </h3>
          <select
            aria-label="Usage period"
            value={period}
            onChange={(event) => setPeriod(event.target.value as UsagePeriodType)}
            className={cn(settingsInputClass, "w-auto px-3 py-1.5 text-sm")}
          >
            <option value="daily">Daily (30 days)</option>
            <option value="monthly">Monthly (12 months)</option>
          </select>
        </div>
        {summary.isPending ? (
          <p className={settingsTextMuted}>Loading usage…</p>
        ) : summary.isError ? (
          <div className="space-y-2">
            <SettingsError>{apiErrorMessage(summary.error, "Couldn't load usage.")}</SettingsError>
            <button type="button" className={settingsBtnSecondary} onClick={() => void summary.refetch()}>
              Retry
            </button>
          </div>
        ) : chartData.length === 0 ? (
          <p className={settingsTextMuted}>No usage recorded yet.</p>
        ) : (
          <div className="h-56 w-full" role="img" aria-label="Prompt and completion tokens per period">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--fb-brain-surface-border)" vertical={false} />
                <XAxis dataKey="period" tick={{ fontSize: 11, fill: "var(--fb-brain-text-subtle)" }} />
                <YAxis tick={{ fontSize: 11, fill: "var(--fb-brain-text-subtle)" }} width={48} />
                <Tooltip
                  contentStyle={{
                    background: "var(--fb-brain-modal-bg)",
                    border: "1px solid var(--fb-brain-surface-border)",
                    color: "var(--fb-brain-text)",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="prompt" name="Prompt" stackId="tokens" fill="var(--fb-brain-btn)" />
                <Bar dataKey="completion" name="Completion" stackId="tokens" fill="var(--fb-brain-accent)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      <section aria-labelledby="usage-records" className="space-y-2">
        <h3 id="usage-records" className={settingsTextLabel}>
          Requests
        </h3>
        {records.isPending ? (
          <p className={settingsTextMuted}>Loading requests…</p>
        ) : records.isError ? (
          <div className="space-y-2">
            <SettingsError>{apiErrorMessage(records.error, "Couldn't load your requests.")}</SettingsError>
            <button type="button" className={settingsBtnSecondary} onClick={() => void records.refetch()}>
              Retry
            </button>
          </div>
        ) : records.data.pagination.count === 0 ? (
          <p className={settingsTextMuted}>No requests yet.</p>
        ) : (
          <div className="overflow-x-auto" aria-busy={records.isPlaceholderData}>
            <table className={cn("w-full text-left text-sm", records.isPlaceholderData && "opacity-60")}>
              <caption className="sr-only">Your AI requests, newest first</caption>
              <thead className="text-xs uppercase text-[var(--fb-brain-text-subtle)]">
                <tr>
                  <th scope="col" className="py-2 pr-3 font-medium">Date</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Model</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Type</th>
                  <th scope="col" className="py-2 pr-3 text-right font-medium">Tokens</th>
                  <th scope="col" className="py-2 text-right font-medium">Cost (USD)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--fb-brain-surface-border)]">
                {records.data.results.map((row) => (
                  <tr key={row.id}>
                    <td className="py-2 pr-3 text-[var(--fb-brain-text-muted)]">{formatIsoDate(row.created_at.slice(0, 10))}</td>
                    <td className="py-2 pr-3 text-[var(--fb-brain-heading)]">{row.model}</td>
                    <td className="py-2 pr-3 text-[var(--fb-brain-text-muted)]">{row.request_type}</td>
                    <td className="py-2 pr-3 text-right">{numberFormat.format(row.total_tokens)}</td>
                    <td className="py-2 text-right">{row.estimated_cost_usd ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {recordsMeta && (recordsMeta.total_pages > 1 || recordsMeta.page > 1) ? (
              <nav aria-label="Requests pages" className="mt-3 flex items-center justify-between gap-3">
                <button
                  type="button"
                  className={cn("px-3 py-1.5 text-xs", settingsBtnSecondary)}
                  disabled={!recordsMeta.has_previous || records.isPlaceholderData}
                  onClick={() => setRecordsPage((page) => Math.max(1, page - 1))}
                >
                  Previous
                </button>
                <span className={settingsTextMuted} aria-live="polite">
                  Page {recordsMeta.page} of {recordsMeta.total_pages}
                </span>
                <button
                  type="button"
                  className={cn("px-3 py-1.5 text-xs", settingsBtnSecondary)}
                  disabled={!recordsMeta.has_next || records.isPlaceholderData}
                  onClick={() => setRecordsPage((page) => page + 1)}
                >
                  Next
                </button>
              </nav>
            ) : null}
          </div>
        )}
      </section>
    </div>
  );
}
