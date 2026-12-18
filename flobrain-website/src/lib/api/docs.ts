/**
 * My Docs: documents and attachments owned by the caller.
 *
 *   GET/POST          /api/docs/
 *   GET/PATCH/DELETE  /api/docs/{id}/
 *   GET/POST          /api/docs/attachments/
 *   PATCH/DELETE      /api/docs/attachments/{id}/
 *
 * List/recent fetchers and v2Keys live in src/lib/v2-api.ts.
 */

import { apiClient } from "../axios";
import { downloadFile } from "./common";
import type { AttachmentApi } from "../v2-api";

export type DocumentDetailApi = {
  id: number;
  title: string;
  /** HTML from the editor. Never render it raw; see sanitizeDocHtml. */
  content: string;
  is_favorite: boolean;
  created_at: string;
  updated_at: string;
};

export type DocumentWrite = {
  title?: string;
  content?: string;
  is_favorite?: boolean;
};

/** Backend limit (docs/models.py Document.title / DocumentAttachment.name). */
export const DOC_TITLE_MAX = 255;
export const DEFAULT_DOC_TITLE = "Untitled Document";

export const docKeys = {
  detail: (id: number) => ["v2", "docs", "detail", id] as const,
};

export function cleanDocTitle(title: string): string {
  return (title.trim() || DEFAULT_DOC_TITLE).slice(0, DOC_TITLE_MAX);
}

export async function fetchDocument(id: number): Promise<DocumentDetailApi> {
  const { data } = await apiClient.get<DocumentDetailApi>(`/api/docs/${id}/`);
  return data;
}

export async function createDocument(body: { title: string; content: string }): Promise<DocumentDetailApi> {
  const { data } = await apiClient.post<DocumentDetailApi>("/api/docs/", {
    title: cleanDocTitle(body.title),
    content: body.content,
  });
  return data;
}

export async function updateDocument(id: number, body: DocumentWrite): Promise<DocumentDetailApi> {
  const payload: DocumentWrite = { ...body };
  if (payload.title !== undefined) payload.title = cleanDocTitle(payload.title);
  const { data } = await apiClient.patch<DocumentDetailApi>(`/api/docs/${id}/`, payload);
  return data;
}

export async function deleteDocument(id: number): Promise<void> {
  await apiClient.delete(`/api/docs/${id}/`);
}

export async function updateAttachment(
  id: number,
  body: { name?: string; is_favorite?: boolean }
): Promise<AttachmentApi> {
  const { data } = await apiClient.patch<AttachmentApi>(`/api/docs/attachments/${id}/`, body);
  return data;
}

export async function deleteAttachment(id: number): Promise<void> {
  await apiClient.delete(`/api/docs/attachments/${id}/`);
}

/**
 * Downloads an attachment through the authenticated, owner-only endpoint.
 * The path is built from the id (never taken from a response URL).
 */
export function downloadAttachment(id: number, name: string): Promise<void> {
  return downloadFile(`/api/docs/attachments/${id}/download/`, name || `attachment-${id}`);
}

// ─── HTML sanitising for the editor ───────────────────────────────────────────

const ALLOWED_TAGS = new Set([
  "P", "DIV", "BR", "B", "STRONG", "I", "EM", "U", "H1", "H2", "UL", "OL", "LI", "SPAN",
]);
const ALLOWED_ALIGN = new Set(["left", "center", "right", "justify"]);

function copyNode(source: Node, target: Node, doc: Document) {
  source.childNodes.forEach((child) => {
    if (child.nodeType === Node.TEXT_NODE) {
      target.appendChild(doc.createTextNode(child.textContent ?? ""));
      return;
    }
    if (child.nodeType !== Node.ELEMENT_NODE) return;
    const element = child as Element;
    if (!ALLOWED_TAGS.has(element.tagName)) {
      // Drop script/style entirely; keep the text of any other unknown tag.
      if (element.tagName === "SCRIPT" || element.tagName === "STYLE") return;
      copyNode(element, target, doc);
      return;
    }
    const clean = doc.createElement(element.tagName.toLowerCase());
    // Only text-align survives (the editor's alignment buttons set it).
    const align = (element as HTMLElement).style?.textAlign;
    if (align && ALLOWED_ALIGN.has(align)) clean.setAttribute("style", `text-align: ${align}`);
    copyNode(element, clean, doc);
    target.appendChild(clean);
  });
}

/**
 * Rebuilds stored editor HTML from an allow-list of formatting tags, dropping
 * every attribute except text-align. Returns a detached fragment.
 */
export function sanitizeDocHtml(html: string): DocumentFragment {
  const parsed = new DOMParser().parseFromString(html, "text/html");
  const fragment = document.createDocumentFragment();
  copyNode(parsed.body, fragment, document);
  return fragment;
}
