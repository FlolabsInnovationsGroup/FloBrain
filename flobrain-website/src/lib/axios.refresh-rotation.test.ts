import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "./axios";

function unauthorized(config: InternalAxiosRequestConfig) {
  return Promise.reject(
    new AxiosError("401", AxiosError.ERR_BAD_REQUEST, config, undefined, {
      status: 401,
      statusText: "Unauthorized",
      data: { detail: "Token expired" },
      headers: {},
      config,
    })
  );
}

describe("refresh token rotation", () => {
  const originalAdapter = apiClient.defaults.adapter;

  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("flobrain_access_token", "old-access");
    localStorage.setItem("flobrain_refresh_token", "old-refresh");
    // Requests with the old access token get 401; the new one succeeds.
    apiClient.defaults.adapter = async (config) => {
      const auth = String(config.headers?.Authorization ?? "");
      if (auth === "Bearer new-access") {
        return { data: { ok: true }, status: 200, statusText: "OK", headers: {}, config };
      }
      return unauthorized(config);
    };
  });

  afterEach(() => {
    apiClient.defaults.adapter = originalAdapter;
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("stores the new refresh token the backend returns", async () => {
    const post = vi.spyOn(axios, "post").mockResolvedValue({
      data: { access: "new-access", refresh: "new-refresh" },
    });

    const res = await apiClient.get("/api/profile/");

    expect(res.data).toEqual({ ok: true });
    expect(post).toHaveBeenCalledWith(expect.stringContaining("/api/auth/refresh/"), {
      refresh: "old-refresh",
    });
    expect(localStorage.getItem("flobrain_access_token")).toBe("new-access");
    expect(localStorage.getItem("flobrain_refresh_token")).toBe("new-refresh");
  });

  it("sends one refresh for several requests that fail together", async () => {
    let release: (value: unknown) => void = () => {};
    const post = vi.spyOn(axios, "post").mockReturnValue(
      new Promise((resolve) => {
        release = resolve;
      }) as ReturnType<typeof axios.post>
    );

    const all = Promise.all([
      apiClient.get("/api/profile/"),
      apiClient.get("/api/teams/"),
      apiClient.get("/api/tasks/assigned-to-me/"),
    ]);
    await vi.waitFor(() => expect(post).toHaveBeenCalled());
    release({ data: { access: "new-access", refresh: "new-refresh" } });

    const results = await all;
    expect(results.map((r) => r.status)).toEqual([200, 200, 200]);
    expect(post).toHaveBeenCalledTimes(1);
  });
});
