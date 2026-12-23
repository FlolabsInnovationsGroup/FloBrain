/**
 * Personal provider API keys.
 *
 *   GET/POST  /api/keys/              (GET leaves out deleted keys)
 *   PATCH     /api/keys/{id}/         label only; 404 for deleted/others' keys
 *   DELETE    /api/keys/{id}/
 *   POST      /api/keys/{id}/validate/
 *
 * The key value is write-only: it is sent once in createKey and never
 * returned, stored or logged by the frontend.
 */

import { apiClient } from "../axios";

export type KeyProvider = "openai";
export type KeyState = "active" | "pending" | "disabled" | "deleted" | "expired";

export const KEY_PROVIDERS: { value: KeyProvider; label: string }[] = [
  { value: "openai", label: "OpenAI" },
];

/** Backend limits (keys/serializers.py UserKeyCreateSerializer). */
export const KEY_LIMITS = { keyMin: 8, keyMax: 512, label: 255 } as const;

export type ProviderKeyApi = {
  id: string;
  provider: KeyProvider;
  source: "customer" | "platform";
  label: string;
  scope_id: string;
  /** null once every version was deleted. */
  version: number | null;
  state: KeyState | null;
  created_at: string;
  updated_at: string;
};

export type CreateKeyPayload = {
  provider: KeyProvider;
  label: string;
  api_key: string;
};

export type CreatedKeyApi = {
  id: string;
  provider: KeyProvider;
  source: string;
  label: string;
  version: number;
  state: KeyState;
  scope_id: string;
};

export type KeyValidationApi = {
  status: "valid" | "rejected" | "indeterminate";
  reason_code: string;
  version: number;
  state: KeyState;
};

export const keysKeys = {
  all: ["keys"] as const,
};

/** Lists the caller's keys, newest first. The server already leaves out deleted keys. */
export async function fetchKeys(): Promise<ProviderKeyApi[]> {
  const { data } = await apiClient.get<ProviderKeyApi[]>("/api/keys/");
  return data;
}

/** Client-side check matching the backend rename rules (label max 255). */
export function validateKeyLabel(label: string): string | null {
  if (label.trim().length > KEY_LIMITS.label) return `The label must be at most ${KEY_LIMITS.label} characters.`;
  return null;
}

/** Renames a key. Only the label can change; an empty label clears it. */
export async function renameKey(id: string, label: string): Promise<ProviderKeyApi> {
  const { data } = await apiClient.patch<ProviderKeyApi>(`/api/keys/${encodeURIComponent(id)}/`, {
    label: label.trim(),
  });
  return data;
}

export function validateKeyInput(payload: CreateKeyPayload): string | null {
  const key = payload.api_key.trim();
  if (!key) return "Enter the API key.";
  if (key.length < KEY_LIMITS.keyMin) return `The key must be at least ${KEY_LIMITS.keyMin} characters.`;
  if (key.length > KEY_LIMITS.keyMax) return `The key must be at most ${KEY_LIMITS.keyMax} characters.`;
  if (payload.label.length > KEY_LIMITS.label) return `The label must be at most ${KEY_LIMITS.label} characters.`;
  if (!KEY_PROVIDERS.some((p) => p.value === payload.provider)) return "Pick a provider.";
  return null;
}

export async function createKey(payload: CreateKeyPayload): Promise<CreatedKeyApi> {
  const { data } = await apiClient.post<CreatedKeyApi>("/api/keys/", {
    provider: payload.provider,
    label: payload.label.trim(),
    api_key: payload.api_key.trim(),
  });
  return data;
}

export async function deleteKey(id: string): Promise<void> {
  await apiClient.delete(`/api/keys/${encodeURIComponent(id)}/`);
}

export async function validateKey(id: string): Promise<KeyValidationApi> {
  const { data } = await apiClient.post<KeyValidationApi>(`/api/keys/${encodeURIComponent(id)}/validate/`);
  return data;
}
