import { describe, it, expect, vi, beforeEach } from "vitest";
import { apiClient } from "./axios";
import { api } from "./api";

vi.mock("./axios", () => ({
  apiClient: {
    request: vi.fn(),
  },
  getApiBaseUrl: () => "http://test.local",
}));

const mockRequest = vi.mocked(apiClient.request);

describe("api.request error normalization", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("returns FloBrain connect message for network/unreachable failures", async () => {
    mockRequest.mockRejectedValue({
      message: "Network Error",
      response: undefined,
    });

    const result = await api.getDashboardHealth();

    expect(result.error).toBe("Couldn't connect to FloBrain");
    expect(result.status).toBe(0);
    expect(result.fieldErrors).toBeUndefined();
  });

  it("preserves a meaningful backend-provided error message", async () => {
    mockRequest.mockRejectedValue({
      message: "Request failed with status code 503",
      response: {
        status: 503,
        data: { detail: "Dashboard service is unavailable" },
      },
    });

    const result = await api.getDashboardHealth();

    expect(result.error).toBe("Dashboard service is unavailable");
    expect(result.status).toBe(503);
  });

  it("falls back when the response has no usable backend error message", async () => {
    mockRequest.mockRejectedValue({
      message: "Request failed with status code 500",
      response: {
        status: 500,
        data: {},
      },
    });

    const result = await api.getDashboardHealth();

    expect(result.error).toBe("Couldn't connect to FloBrain");
    expect(result.status).toBe(500);
  });

  it("returns the first field error as the message and the field map", async () => {
    mockRequest.mockRejectedValue({
      message: "Request failed with status code 400",
      response: {
        status: 400,
        data: { email: ["Email is already registered."], password: ["Too short."] },
      },
    });

    const result = await api.getDashboardHealth();

    expect(result.error).toBe("Email: Email is already registered.");
    expect(result.fieldErrors).toEqual({
      email: "Email is already registered.",
      password: "Too short.",
    });
    expect(result.status).toBe(400);
  });

  it("uses the non-field error without a prefix", async () => {
    mockRequest.mockRejectedValue({
      response: { status: 401, data: { detail: "Invalid email or password." } },
    });

    const result = await api.getDashboardHealth();

    expect(result.error).toBe("Invalid email or password.");
    expect(result.fieldErrors).toBeUndefined();
  });
});
