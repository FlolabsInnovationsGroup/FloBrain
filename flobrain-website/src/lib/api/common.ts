/**
 * Shared helpers for the V2 API modules in src/lib/api/.
 * All requests go through apiClient (JWT + refresh handled there).
 */

import axios from "axios";
import { apiClient } from "../axios";

/** Pagination block returned by flobrain.api_support.paginate. */
export type PaginationMeta = {
  count: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
};

export type Paginated<T> = {
  results: T[];
  pagination: PaginationMeta;
};

/*
 * Backend error format (one shape for every endpoint, see
 * flobrain-core/backend/flobrain/api_errors.py):
 *   - non-field errors: {"detail": "<message>"} (optionally "code": "<slug>")
 *   - validation errors: {"field": ["msg", ...], "non_field_errors": [...]}
 */

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function firstMessage(value: unknown): string | undefined {
  if (typeof value === "string") return value.trim() ? value : undefined;
  if (Array.isArray(value)) {
    for (const item of value) {
      const message = firstMessage(item);
      if (message) return message;
    }
    return undefined;
  }
  if (isRecord(value)) {
    for (const inner of Object.values(value)) {
      const message = firstMessage(inner);
      if (message) return message;
    }
  }
  return undefined;
}

/** "member_ids" -> "Member ids", for showing which field an error belongs to. */
function fieldLabel(field: string): string {
  const words = field.replace(/[_-]+/g, " ").trim();
  return words ? words.charAt(0).toUpperCase() + words.slice(1) : field;
}

/**
 * One readable message from an error response body, or undefined when the
 * body carries none. Use it with fetch(); axios callers use apiErrorMessage.
 */
export function apiErrorDetail(data: unknown): string | undefined {
  if (typeof data === "string") {
    return data.trim() && data.length < 300 && !data.trimStart().startsWith("<") ? data : undefined;
  }
  if (!isRecord(data)) return undefined;
  if (typeof data.detail === "string" && data.detail.trim()) return data.detail;
  for (const [field, value] of Object.entries(data)) {
    if (field === "code") continue;
    const message = firstMessage(value);
    if (message) return field === "non_field_errors" ? message : `${fieldLabel(field)}: ${message}`;
  }
  return undefined;
}

/** Field → first message from a validation error body ("detail"/"code" excluded). */
export function fieldErrorsFromData(data: unknown): Record<string, string> {
  if (!isRecord(data)) return {};
  const out: Record<string, string> = {};
  for (const [field, value] of Object.entries(data)) {
    if (field === "detail" || field === "code") continue;
    const message = firstMessage(value);
    if (message) out[field] = message;
  }
  return out;
}

/**
 * Turns an API error into one readable message.
 * DRF returns {"detail": "..."} or {"field": ["msg", ...]}.
 */
export function apiErrorMessage(error: unknown, fallback = "Something went wrong. Please try again."): string {
  if (!axios.isAxiosError(error)) {
    return error instanceof Error && error.message ? error.message : fallback;
  }
  const message = apiErrorDetail(error.response?.data);
  if (message) return message;
  if (error.response?.status === 403) return "You don't have permission to do this.";
  if (error.response?.status === 404) return "Not found.";
  return fallback;
}

/** Field → first message for a 400/422 validation error; {} for anything else. */
export function apiFieldErrors(error: unknown): Record<string, string> {
  return axios.isAxiosError(error) ? fieldErrorsFromData(error.response?.data) : {};
}

/** HTTP status of an API error, or undefined for network errors. */
export function apiErrorStatus(error: unknown): number | undefined {
  return axios.isAxiosError(error) ? error.response?.status : undefined;
}

function filenameFromDisposition(header: string | undefined, fallback: string): string {
  if (!header) return fallback;
  const star = /filename\*=UTF-8''([^;]+)/i.exec(header);
  if (star) {
    try {
      return decodeURIComponent(star[1].trim());
    } catch {
      /* fall through */
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(header);
  return plain ? plain[1].trim() : fallback;
}

/**
 * Downloads an authenticated file (PDF, .ics, attachment) and saves it.
 * A plain <a href> can't send the Bearer token, so the file is fetched as a
 * Blob and saved through a temporary object URL.
 */
export async function downloadFile(path: string, fallbackName: string, params?: Record<string, string>): Promise<void> {
  const response = await apiClient.get<Blob>(path, { params, responseType: "blob" });
  const name = filenameFromDisposition(
    response.headers["content-disposition"] as string | undefined,
    fallbackName
  );
  const url = URL.createObjectURL(response.data);
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.rel = "noopener";
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    // Give the browser a moment to start the download before revoking.
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
