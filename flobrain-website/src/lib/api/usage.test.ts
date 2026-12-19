import { AxiosError, AxiosHeaders } from "axios";
import { beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() }));
vi.mock("../axios", () => ({ apiClient: http }));

function axiosError(status: number, data: unknown) {
  const headers = new AxiosHeaders();
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", { headers }, null, {
    status,
    statusText: "",
    data,
    headers,
    config: { headers },
  });
}

beforeEach(() => {
  vi.resetAllMocks();
});

import { fetchUsageQuota, fetchUsageRecords, fetchUsageSummary, quotaPercent, summaryChartData } from "./usage";

describe("usage api", () => {
  it("returns null quota on 404 and rethrows other errors", async () => {
    http.get.mockRejectedValueOnce(axiosError(404, { detail: "No quota record found for this user" }));
    expect(await fetchUsageQuota()).toBeNull();
    http.get.mockRejectedValueOnce(axiosError(500, {}));
    await expect(fetchUsageQuota()).rejects.toBeInstanceOf(AxiosError);
  });

  it("clamps the summary limit and reads records", async () => {
    http.get.mockResolvedValue({ data: [] });
    await fetchUsageSummary("daily", 500);
    expect(http.get).toHaveBeenCalledWith("/api/usage/summary/", { params: { period_type: "daily", limit: 100 } });
  });

  it("requests a page of records with clamped paging params", async () => {
    const page = {
      results: [{ id: "r1" }],
      pagination: { count: 21, page: 2, page_size: 20, total_pages: 2, has_next: false, has_previous: true },
    };
    http.get.mockResolvedValue({ data: page });
    expect(await fetchUsageRecords(2)).toEqual(page);
    expect(http.get).toHaveBeenLastCalledWith("/api/usage/records/", { params: { page: 2, page_size: 20 } });
    await fetchUsageRecords(0, 1000);
    expect(http.get).toHaveBeenLastCalledWith("/api/usage/records/", { params: { page: 1, page_size: 100 } });
  });

  it("shapes chart data oldest first and computes quota percent", () => {
    const rows = [
      { id: "2", period_start: "2026-12-02", period_end: "", period_type: "daily" as const, total_tokens: 3, prompt_tokens: 1, completion_tokens: 2, request_count: 1 },
      { id: "1", period_start: "2026-12-01", period_end: "", period_type: "daily" as const, total_tokens: 5, prompt_tokens: 4, completion_tokens: 1, request_count: 2 },
    ];
    expect(summaryChartData(rows).map((r) => r.period)).toEqual(["2026-12-01", "2026-12-02"]);
    expect(quotaPercent(50, 200)).toBe(25);
    expect(quotaPercent(500, 200)).toBe(100);
    expect(quotaPercent(5, null)).toBeNull();
  });
});
