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
  createDocument,
  deleteAttachment,
  deleteDocument,
  fetchDocument,
  sanitizeDocHtml,
  updateAttachment,
  updateDocument,
} from "./docs";

function html(fragment: DocumentFragment) {
  const div = document.createElement("div");
  div.appendChild(fragment);
  return div.innerHTML;
}

describe("docs api", () => {
  it("calls the document and attachment endpoints", async () => {
    http.get.mockResolvedValue({ data: { id: 1 } });
    await fetchDocument(1);
    expect(http.get).toHaveBeenCalledWith("/api/docs/1/");
    http.post.mockResolvedValue({ data: { id: 2 } });
    await createDocument({ title: "  ", content: "<p>x</p>" });
    expect(http.post).toHaveBeenCalledWith("/api/docs/", { title: "Untitled Document", content: "<p>x</p>" });
    http.patch.mockResolvedValue({ data: {} });
    await updateDocument(2, { title: "t".repeat(300) });
    expect(http.patch).toHaveBeenCalledWith("/api/docs/2/", { title: "t".repeat(255) });
    await updateAttachment(5, { is_favorite: true });
    expect(http.patch).toHaveBeenLastCalledWith("/api/docs/attachments/5/", { is_favorite: true });
    await deleteDocument(2);
    expect(http.delete).toHaveBeenCalledWith("/api/docs/2/");
    await deleteAttachment(5);
    expect(http.delete).toHaveBeenLastCalledWith("/api/docs/attachments/5/");
  });

  it("strips scripts, handlers and links from stored HTML", () => {
    const out = html(
      sanitizeDocHtml(
        '<h1 onclick="x()">Hi</h1><script>alert(1)</script><img src=x onerror="alert(1)"><a href="javascript:x">link</a><p style="text-align: center; color: red">ok</p>'
      )
    );
    expect(out).toBe('<h1>Hi</h1>link<p style="text-align: center">ok</p>');
  });
});

describe("downloadAttachment", () => {
  it("fetches the owner-only endpoint built from the id, as a blob", async () => {
    const { downloadAttachment } = await import("./docs");
    http.get.mockResolvedValueOnce({ data: new Blob(["x"]), headers: {} });
    const createObjectURL = vi.fn(() => "blob:1");
    const revokeObjectURL = vi.fn();
    Object.assign(URL, { createObjectURL, revokeObjectURL });

    await downloadAttachment(7, "notes.txt");

    expect(http.get).toHaveBeenCalledWith("/api/docs/attachments/7/download/", {
      params: undefined,
      responseType: "blob",
    });
    expect(createObjectURL).toHaveBeenCalled();
  });
});
