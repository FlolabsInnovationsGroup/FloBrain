import { beforeEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() }));
const download = vi.hoisted(() => vi.fn());
vi.mock("./axios", () => ({ apiClient: http }));
vi.mock("./api/common", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api/common")>()),
  downloadFile: download,
}));

import {
  deleteVaultFile,
  downloadVaultFile,
  requestVaultUpload,
  reviewVaultUpload,
  searchVaultFiles,
  setVaultFileStarred,
  validateVaultDraft,
} from "./vault-api";
import type { VaultUploadDraft } from "@/types/vault";

function draft(overrides: Partial<VaultUploadDraft> = {}): VaultUploadDraft {
  const file = new File(["%PDF-1.4"], "Spec.pdf", { type: "application/pdf" });
  return {
    file,
    fileName: "Spec",
    originalFileName: "Spec.pdf",
    sizeBytes: file.size,
    project: "P",
    team: "T",
    version: "v1",
    wip: false,
    tags: ["a"],
    keywords: [],
    description: "",
    ...overrides,
  };
}

beforeEach(() => {
  vi.resetAllMocks();
});

describe("vault api", () => {
  it("sends only non-empty search params", async () => {
    http.get.mockResolvedValue({ data: { count: 0, results: [] } });
    await searchVaultFiles({ query: " wireframe ", keyword: "", fileType: "PDF", team: "", project: "", version: "", status: "approved" });
    expect(http.get).toHaveBeenCalledWith("/api/vault/files/", {
      params: { ordering: "-updated_at", q: "wireframe", file_type: "PDF", status: "approved" },
    });
  });

  it("validates uploads like the backend", () => {
    expect(validateVaultDraft(draft())).toBeNull();
    expect(validateVaultDraft(draft({ file: null }))).toMatch(/Choose a file/);
    expect(validateVaultDraft(draft({ file: new File(["x"], "evil.exe") }))).toMatch(/not allowed/);
    expect(validateVaultDraft(draft({ version: "latest" }))).toMatch(/version like/);
  });

  it("uploads multipart with JSON-encoded lists", async () => {
    http.post.mockResolvedValue({ data: { id: "9", status: "pending_approval" } });
    await requestVaultUpload(draft(), "new_version", "4");
    const [url, form, config] = http.post.mock.calls[0];
    expect(url).toBe("/api/vault/files/");
    expect(config).toEqual({ headers: { "Content-Type": "multipart/form-data" } });
    const body = form as FormData;
    expect(body.get("file_name")).toBe("Spec");
    expect(body.get("mode")).toBe("new_version");
    expect(body.get("replaces")).toBe("4");
    expect(body.get("tags")).toBe('["a"]');
    expect(body.get("file")).toBeInstanceOf(File);
  });

  it("stars, reviews, deletes and downloads", async () => {
    await setVaultFileStarred("3", true);
    expect(http.patch).toHaveBeenCalledWith("/api/vault/files/3/", { is_starred: true });
    await reviewVaultUpload("3", "request_changes", "Fix it");
    expect(http.post).toHaveBeenCalledWith("/api/vault/approvals/3/", { decision: "request_changes", note: "Fix it" });
    await deleteVaultFile("3");
    expect(http.delete).toHaveBeenCalledWith("/api/vault/files/3/");
    await downloadVaultFile({ id: "3", fileName: "Spec.pdf" });
    expect(download).toHaveBeenCalledWith("/api/vault/files/3/download/", "Spec.pdf");
  });
});
