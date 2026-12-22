/**
 * Shared AI model registry.
 *
 *   GET                 /api/model-registry/        any signed-in user
 *   GET                 /api/model-registry/names/
 *   GET                 /api/model-registry/{id}/
 *   POST                /api/model-registry/        admin only (403 otherwise)
 *   PATCH/DELETE        /api/model-registry/{id}/   admin only
 */

import { apiClient } from "../axios";

export type ProviderType = "private" | "open-source";
export type ModelInputType = "text" | "image" | "audio" | "video" | "document";

export const PROVIDER_TYPES: { value: ProviderType; label: string }[] = [
  { value: "private", label: "Private" },
  { value: "open-source", label: "Open source" },
];

export const INPUT_TYPES: { value: ModelInputType; label: string }[] = [
  { value: "text", label: "Text" },
  { value: "image", label: "Image" },
  { value: "audio", label: "Audio" },
  { value: "video", label: "Video" },
  { value: "document", label: "Document" },
];

/** Backend limits (model_registry/models.py + serializers.py). */
export const MODEL_LIMITS = { name: 200, providerName: 200, capability: 100 } as const;

export type AIModelApi = {
  id: number;
  name: string;
  provider_name: string;
  provider_type: ProviderType;
  supported_input_types: ModelInputType[];
  capabilities: string[];
  created_at: string;
  updated_at: string;
};

export type AIModelWrite = {
  name: string;
  provider_name: string;
  provider_type: ProviderType;
  supported_input_types: ModelInputType[];
  capabilities: string[];
};

export const modelKeys = {
  all: ["model-registry"] as const,
  names: ["model-registry", "names"] as const,
  detail: (id: number) => ["model-registry", id] as const,
};

export async function fetchModels(): Promise<AIModelApi[]> {
  const { data } = await apiClient.get<AIModelApi[]>("/api/model-registry/");
  return data;
}

export async function fetchModelNames(): Promise<string[]> {
  const { data } = await apiClient.get<string[]>("/api/model-registry/names/");
  return data;
}

export async function fetchModel(id: number): Promise<AIModelApi> {
  const { data } = await apiClient.get<AIModelApi>(`/api/model-registry/${id}/`);
  return data;
}

/** Splits "a, b,,c" into trimmed unique capabilities. */
export function parseCapabilities(text: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const raw of text.split(",")) {
    const value = raw.trim();
    const key = value.toLowerCase();
    if (value && !seen.has(key)) {
      seen.add(key);
      out.push(value);
    }
  }
  return out;
}

export function validateModel(body: AIModelWrite): string | null {
  if (!body.name.trim()) return "Enter the model name.";
  if (body.name.length > MODEL_LIMITS.name) return `The name must be at most ${MODEL_LIMITS.name} characters.`;
  if (!body.provider_name.trim()) return "Enter the provider name.";
  if (body.provider_name.length > MODEL_LIMITS.providerName)
    return `The provider must be at most ${MODEL_LIMITS.providerName} characters.`;
  if (body.supported_input_types.length === 0) return "Pick at least one input type.";
  if (body.capabilities.length === 0) return "Add at least one capability.";
  if (body.capabilities.some((c) => c.length > MODEL_LIMITS.capability))
    return `Each capability must be at most ${MODEL_LIMITS.capability} characters.`;
  return null;
}

export async function createModel(body: AIModelWrite): Promise<AIModelApi> {
  const { data } = await apiClient.post<AIModelApi>("/api/model-registry/", body);
  return data;
}

export async function updateModel(id: number, body: Partial<AIModelWrite>): Promise<AIModelApi> {
  const { data } = await apiClient.patch<AIModelApi>(`/api/model-registry/${id}/`, body);
  return data;
}

export async function deleteModel(id: number): Promise<void> {
  await apiClient.delete(`/api/model-registry/${id}/`);
}
