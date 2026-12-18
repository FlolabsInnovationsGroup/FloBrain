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

import { fetchNotionStatus, triggerNotionSync } from "./integrations";

describe("integrations api", () => {
  it("reads status and queues a sync", async () => {
    http.get.mockResolvedValue({ data: { enabled: true, sources: [], counts: {} } });
    expect((await fetchNotionStatus()).enabled).toBe(true);
    expect(http.get).toHaveBeenCalledWith("/api/integrations/notion/status/");
    http.post.mockResolvedValue({ data: { detail: "Notion sync queued.", full: true } });
    await triggerNotionSync(true);
    expect(http.post).toHaveBeenCalledWith("/api/integrations/notion/sync/", { full: true });
  });

  it("surfaces 403 for non-admins", async () => {
    http.get.mockRejectedValue(axiosError(403, { detail: "The 'admin' role is required for this action" }));
    await expect(fetchNotionStatus()).rejects.toMatchObject({ response: { status: 403 } });
  });
});
