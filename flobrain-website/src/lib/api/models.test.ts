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

import { createModel, deleteModel, fetchModel, fetchModelNames, parseCapabilities, updateModel, validateModel } from "./models";

describe("model registry api", () => {
  it("calls every endpoint", async () => {
    http.get.mockResolvedValue({ data: [] });
    await fetchModelNames();
    expect(http.get).toHaveBeenCalledWith("/api/model-registry/names/");
    await fetchModel(3);
    expect(http.get).toHaveBeenLastCalledWith("/api/model-registry/3/");
    http.post.mockResolvedValue({ data: {} });
    const body = { name: "m", provider_name: "p", provider_type: "private" as const, supported_input_types: ["text" as const], capabilities: ["x"] };
    await createModel(body);
    expect(http.post).toHaveBeenCalledWith("/api/model-registry/", body);
    http.patch.mockResolvedValue({ data: {} });
    await updateModel(3, { name: "n" });
    expect(http.patch).toHaveBeenCalledWith("/api/model-registry/3/", { name: "n" });
    await deleteModel(3);
    expect(http.delete).toHaveBeenCalledWith("/api/model-registry/3/");
  });

  it("parses and validates", () => {
    expect(parseCapabilities(" a, b,,A , c")).toEqual(["a", "b", "c"]);
    const base = { name: "m", provider_name: "p", provider_type: "private" as const, supported_input_types: ["text" as const], capabilities: ["x"] };
    expect(validateModel(base)).toBeNull();
    expect(validateModel({ ...base, supported_input_types: [] })).toMatch(/input type/);
    expect(validateModel({ ...base, capabilities: ["y".repeat(101)] })).toMatch(/100/);
  });
});
