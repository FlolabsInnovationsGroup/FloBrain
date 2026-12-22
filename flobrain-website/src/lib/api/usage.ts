/**
 * Token usage for the signed-in user.
 *
 *   GET /api/usage/quota/     404 when no quota record exists yet
 *   GET /api/usage/records/?page=&page_size=   Paginated<UsageRecordApi>, newest first
 *                             (page_size default 20, max 100)
 *   GET /api/usage/summary/?period_type=daily|monthly&limit=1..100
 */

import { apiClient } from "../axios";
import { apiErrorStatus, type Paginated } from "./common";

export type UsageQuotaApi = {
  plan_id: string;
  /** null = unlimited */
  monthly_token_limit: number | null;
  monthly_request_limit: number | null;
  tokens_used_this_period: number;
  requests_used_this_period: number;
  period_reset_at: string;
};

export type UsageRecordApi = {
  id: string;
  provider: string;
  model: string;
  request_type: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  /** Decimal serialised as a string, or null. */
  estimated_cost_usd: string | null;
  created_at: string;
};

export type UsagePeriodType = "daily" | "monthly";

export type UsageSummaryApi = {
  id: string;
  period_start: string;
  period_end: string;
  period_type: UsagePeriodType;
  total_tokens: number;
  prompt_tokens: number;
  completion_tokens: number;
  request_count: number;
};

export const usageKeys = {
  quota: ["usage", "quota"] as const,
  records: (page: number, pageSize: number) => ["usage", "records", page, pageSize] as const,
  summary: (periodType: UsagePeriodType, limit: number) => ["usage", "summary", periodType, limit] as const,
};

/** Returns null when the user has no quota record yet (backend 404). */
export async function fetchUsageQuota(): Promise<UsageQuotaApi | null> {
  try {
    const { data } = await apiClient.get<UsageQuotaApi>("/api/usage/quota/");
    return data;
  } catch (error) {
    if (apiErrorStatus(error) === 404) return null;
    throw error;
  }
}

/** Backend paging limits (usage/views.py UsageRecordsView). */
export const USAGE_RECORDS_PAGE_SIZE = 20;
export const USAGE_RECORDS_MAX_PAGE_SIZE = 100;

export async function fetchUsageRecords(
  page = 1,
  pageSize = USAGE_RECORDS_PAGE_SIZE
): Promise<Paginated<UsageRecordApi>> {
  const safePage = Math.max(1, Math.trunc(page));
  const safeSize = Math.min(USAGE_RECORDS_MAX_PAGE_SIZE, Math.max(1, Math.trunc(pageSize)));
  const { data } = await apiClient.get<Paginated<UsageRecordApi>>("/api/usage/records/", {
    params: { page: safePage, page_size: safeSize },
  });
  return data;
}

export async function fetchUsageSummary(periodType: UsagePeriodType, limit = 12): Promise<UsageSummaryApi[]> {
  const safeLimit = Math.min(100, Math.max(1, Math.trunc(limit)));
  const { data } = await apiClient.get<UsageSummaryApi[]>("/api/usage/summary/", {
    params: { period_type: periodType, limit: safeLimit },
  });
  return data;
}

/** Oldest first, ready for a chart. */
export function summaryChartData(rows: UsageSummaryApi[]) {
  return [...rows]
    .sort((a, b) => a.period_start.localeCompare(b.period_start))
    .map((row) => ({
      period: row.period_start,
      prompt: row.prompt_tokens,
      completion: row.completion_tokens,
      requests: row.request_count,
    }));
}

/** 0-100, or null when the limit is unlimited/zero. */
export function quotaPercent(used: number, limit: number | null): number | null {
  if (!limit || limit <= 0) return null;
  return Math.min(100, Math.round((used / limit) * 100));
}
