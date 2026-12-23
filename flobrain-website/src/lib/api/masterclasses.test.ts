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

import {
  assignMasterclass,
  fetchAssignedMasterclasses,
  fetchMasterclass,
  fetchMasterclasses,
  normalizeProgress,
  safeHttpUrl,
  updateMasterclassProgress,
} from "./masterclasses";

describe("masterclasses api", () => {
  it("lists with search and pagination params", async () => {
    http.get.mockResolvedValue({ data: { results: [], pagination: {} } });
    await fetchMasterclasses({ search: "  ai ", page: 2, page_size: 25 });
    expect(http.get).toHaveBeenCalledWith("/api/masterclasses/", { params: { search: "ai", page: 2, page_size: 25 } });
    await fetchAssignedMasterclasses();
    expect(http.get).toHaveBeenLastCalledWith("/api/masterclasses/assigned-to-me/");
    await fetchMasterclass("abc/../x");
    expect(http.get).toHaveBeenLastCalledWith("/api/masterclasses/abc%2F..%2Fx/");
  });

  it("assigns unique users and omits an empty due date", async () => {
    http.post.mockResolvedValue({ data: { created: 1, updated: 0, assignments: [] } });
    await assignMasterclass("m1", { user_ids: ["u1", "u1", "u2"], due_date: null });
    expect(http.post).toHaveBeenCalledWith("/api/masterclasses/m1/assign/", { user_ids: ["u1", "u2"] });
    await expect(assignMasterclass("m1", { user_ids: [] })).rejects.toThrow(/at least one/);
  });

  it("keeps status and progress consistent", async () => {
    expect(normalizeProgress("completed", 40)).toEqual({ status: "completed", progress: 100 });
    expect(normalizeProgress("not started", 40)).toEqual({ status: "not started", progress: 0 });
    expect(normalizeProgress("in progress", 140)).toEqual({ status: "in progress", progress: 100 });
    http.patch.mockResolvedValue({ data: {} });
    await updateMasterclassProgress("m1", "completed", 10);
    expect(http.patch).toHaveBeenCalledWith("/api/masterclasses/m1/progress/", { status: "completed", progress: 100 });
  });

  it("only allows http(s) links", () => {
    expect(safeHttpUrl("https://notion.so/x")).toBe("https://notion.so/x");
    expect(safeHttpUrl("javascript:alert(1)")).toBeNull();
    expect(safeHttpUrl("")).toBeNull();
  });
});
