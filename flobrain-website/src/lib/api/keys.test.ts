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

import { createKey, deleteKey, fetchKeys, renameKey, validateKey, validateKeyInput, validateKeyLabel } from "./keys";

describe("keys api", () => {
  it("returns the list as the server sends it (deleted keys are filtered server-side)", async () => {
    http.get.mockResolvedValue({ data: [{ id: "a", state: "active" }, { id: "b", state: "pending" }] });
    expect((await fetchKeys()).map((k) => k.id)).toEqual(["a", "b"]);
    expect(http.get).toHaveBeenCalledWith("/api/keys/");
  });

  it("renames with a trimmed label only", async () => {
    http.patch.mockResolvedValue({ data: { id: "k1", label: "Work" } });
    const result = await renameKey("k1", "  Work  ");
    expect(http.patch).toHaveBeenCalledWith("/api/keys/k1/", { label: "Work" });
    expect(result.label).toBe("Work");
  });

  it("checks the label length before renaming", () => {
    expect(validateKeyLabel("x".repeat(256))).toMatch(/at most 255/);
    expect(validateKeyLabel("")).toBeNull();
    expect(validateKeyLabel("Personal")).toBeNull();
  });

  it("surfaces a 404 from rename", async () => {
    http.patch.mockRejectedValue(axiosError(404, { detail: "Not found." }));
    await expect(renameKey("gone", "x")).rejects.toBeInstanceOf(AxiosError);
  });

  it("validates input like the backend", () => {
    expect(validateKeyInput({ provider: "openai", label: "", api_key: "short" })).toMatch(/at least 8/);
    expect(validateKeyInput({ provider: "openai", label: "", api_key: "x".repeat(513) })).toMatch(/at most 512/);
    expect(validateKeyInput({ provider: "openai", label: "", api_key: "sk-12345678" })).toBeNull();
  });

  it("posts the trimmed key and calls validate/delete", async () => {
    http.post.mockResolvedValue({ data: { id: "k1" } });
    await createKey({ provider: "openai", label: " mine ", api_key: "  sk-12345678 " });
    expect(http.post).toHaveBeenCalledWith("/api/keys/", { provider: "openai", label: "mine", api_key: "sk-12345678" });
    await validateKey("k1");
    expect(http.post).toHaveBeenLastCalledWith("/api/keys/k1/validate/");
    await deleteKey("k1");
    expect(http.delete).toHaveBeenCalledWith("/api/keys/k1/");
  });
});
