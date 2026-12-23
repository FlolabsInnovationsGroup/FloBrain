import { beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("./axios", () => ({ apiClient: http, getApiBaseUrl: () => "" }));

import { saveMemory, submitContact, validateContact } from "./api";

beforeEach(() => {
  vi.resetAllMocks();
});

describe("contact", () => {
  it("validates like the backend", () => {
    expect(validateContact({ name: "", email: "x", companyType: "", message: "" })).toEqual({
      name: "This field is required.",
      email: "Enter a valid email address.",
      companyType: "Pick a company type.",
      message: "This field is required.",
    });
    expect(validateContact({ name: "A", email: "a@example.com", companyType: "smb", message: "hi" })).toEqual({});
  });

  it("posts trimmed fields", async () => {
    http.post.mockResolvedValue({ data: { success: true } });
    await submitContact({ name: " A ", email: " a@example.com ", companyType: "smb", message: " hi " });
    expect(http.post).toHaveBeenCalledWith("/api/contact/", {
      name: "A",
      email: "a@example.com",
      companyType: "smb",
      message: "hi",
    });
  });
});

describe("memory save", () => {
  it("posts only the accepted fields", async () => {
    http.post.mockResolvedValue({ data: { status: "saved", node_id: "n1" } });
    await saveMemory({ content: "  remember this ", name: " ", memory_type: "summary", importance: 3 });
    expect(http.post).toHaveBeenCalledWith("/api/memory/save/", {
      content: "remember this",
      memory_type: "summary",
      importance: 1,
    });
  });

  it("rejects empty or oversized content without calling the API", async () => {
    await expect(saveMemory({ content: "   " })).rejects.toThrow(/Write something/);
    await expect(saveMemory({ content: "x".repeat(10001) })).rejects.toThrow(/10000/);
    expect(http.post).not.toHaveBeenCalled();
  });
});
