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
  createPreference,
  deletePreference,
  fetchPresets,
  fetchProfile,
  updatePreference,
  updateProfile,
} from "./settings";

describe("settings api", () => {
  it("reads and patches the profile", async () => {
    http.get.mockResolvedValue({ data: { id: "1", fullName: "A", email: "a@example.com", designation: "", specialization: "" } });
    expect((await fetchProfile()).fullName).toBe("A");
    expect(http.get).toHaveBeenCalledWith("/api/profile/");
    http.patch.mockResolvedValue({ data: { fullName: "B" } });
    await updateProfile({ fullName: "B" });
    expect(http.patch).toHaveBeenCalledWith("/api/profile/", { fullName: "B" });
  });

  it("calls the preference endpoints", async () => {
    http.get.mockResolvedValue({ data: [] });
    await fetchPresets();
    expect(http.get).toHaveBeenCalledWith("/api/settings/presets/");
    http.post.mockResolvedValue({ data: {} });
    await createPreference({ preset: "p1" });
    expect(http.post).toHaveBeenCalledWith("/api/settings/preferences/", { preset: "p1" });
    http.patch.mockResolvedValue({ data: {} });
    await updatePreference("u-1", { preset: null });
    expect(http.patch).toHaveBeenCalledWith("/api/settings/preferences/u-1/", { preset: null });
    await deletePreference("u-1");
    expect(http.delete).toHaveBeenCalledWith("/api/settings/preferences/u-1/");
  });

});
