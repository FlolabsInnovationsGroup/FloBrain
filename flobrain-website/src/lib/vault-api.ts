/**
 * FloVault service layer (backend: flobrain-core/backend/vault/views.py).
 *
 *   GET    /api/vault/files/?q=&keyword=&file_type=&team=&project=&version=&status=&ordering=
 *   POST   /api/vault/files/                 multipart upload → pending approval (or WIP)
 *   POST   /api/vault/files/duplicates/
 *   GET    /api/vault/files/{id}/            {file, versions, related}
 *   PATCH  /api/vault/files/{id}/            {is_starred}
 *   DELETE /api/vault/files/{id}/            team leads / admins (403 otherwise)
 *   GET    /api/vault/files/{id}/download/   authenticated blob download
 *   GET    /api/vault/filters/
 *   GET    /api/vault/approvals/
 *   POST   /api/vault/approvals/{id}/        {decision, note}
 */

import { apiClient } from "./axios";
import { downloadFile } from "./api/common";
import type {
  VaultApprovalListApi,
  VaultApprovals,
  VaultDuplicateCheckApi,
  VaultFileDetail,
  VaultFileDetailApi,
  VaultReviewDecision,
  VaultVersionApi,
  VaultFile,
  VaultFileApi,
  VaultFileListApi,
  VaultFilterOptions,
  VaultFilterOptionsApi,
  VaultSearchParams,
  VaultUploadDraft,
  VaultUploadMode,
  VaultUploadResultApi,
} from "@/types/vault";

/** Backend limits (vault/views.py). */
export const VAULT_LIMITS = {
  fileBytes: 50 * 1024 * 1024,
  fileName: 255,
  description: 2000,
  reviewNote: 2000,
  tag: 50,
  maxTags: 20,
  param: 200,
} as const;

/** Extensions the backend accepts (flobrain ALLOWED_UPLOADS + zip + fig). */
export const VAULT_EXTENSIONS = [
  "pdf", "docx", "txt", "md", "csv", "xlsx", "pptx", "zip", "fig", "png", "jpg", "jpeg", "gif", "webp",
] as const;

const VERSION_RE = /^v?\d{1,4}(\.\d{1,4}){0,3}$/i;

export const vaultKeys = {
  all: ["vault"] as const,
  recent: ["vault", "recent"] as const,
  filters: ["vault", "filters"] as const,
  search: (params: VaultSearchParams) => ["vault", "search", params] as const,
  file: (id: string) => ["vault", "file", id] as const,
  approvals: ["vault", "approvals"] as const,
};

// ─── Mappers ──────────────────────────────────────────────────────────────────

function extensionOf(fileName: string): string {
  const dot = fileName.lastIndexOf(".");
  return dot > 0 ? fileName.slice(dot + 1).toUpperCase() : "";
}

export function mapVaultFile(file: VaultFileApi): VaultFile {
  return {
    id: file.id,
    title: file.title,
    fileName: file.file_name,
    extension: extensionOf(file.file_name),
    fileType: file.file_type,
    team: file.team,
    project: file.project,
    version: file.version,
    status: file.status,
    sizeBytes: file.size_bytes,
    starred: file.is_starred,
    uploadedBy: file.uploaded_by,
    documentOwner: file.document_owner,
    uploadedAt: file.uploaded_at,
    updatedAt: file.updated_at,
    tags: file.tags,
    keywords: file.keywords,
    description: file.description,
    downloadUrl: file.download_url,
    linkUrl: file.link_url ?? null,
    canRemove: file.can_remove,
    supersededBy: file.superseded_by,
    reviewNote: file.review_note ?? null,
  };
}

function mapVersion(version: VaultVersionApi) {
  return {
    version: version.version,
    status: version.status,
    updatedBy: version.updated_by,
    updatedAt: version.updated_at,
    changeNote: version.change_note,
  };
}

function mapFilterOptions(options: VaultFilterOptionsApi): VaultFilterOptions {
  return {
    fileTypes: options.file_types,
    teams: options.teams,
    projects: options.projects,
    versions: options.versions,
    statuses: options.statuses,
  };
}

// ─── Validation ───────────────────────────────────────────────────────────────

function extensionLower(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot > 0 ? name.slice(dot + 1).toLowerCase() : "";
}

/** Client-side checks matching the backend; returns a message or null. */
export function validateVaultDraft(draft: VaultUploadDraft): string | null {
  if (!draft.file) return "Choose a file to upload.";
  const ext = extensionLower(draft.file.name);
  if (!(VAULT_EXTENSIONS as readonly string[]).includes(ext)) {
    return `This file type is not allowed. Allowed: ${VAULT_EXTENSIONS.join(", ")}.`;
  }
  if (draft.file.size === 0) return "The file is empty.";
  if (draft.file.size > VAULT_LIMITS.fileBytes) return "The file is larger than 50 MB.";
  if (!draft.fileName.trim()) return "Add a file name.";
  if (draft.fileName.length > VAULT_LIMITS.fileName) return `The file name must be at most ${VAULT_LIMITS.fileName} characters.`;
  if (!VERSION_RE.test(draft.version.trim())) return "Use a version like v1, v2.3 or 1.0.";
  if (draft.description.length > VAULT_LIMITS.description)
    return `The description must be at most ${VAULT_LIMITS.description} characters.`;
  for (const list of [draft.tags, draft.keywords]) {
    if (list.length > VAULT_LIMITS.maxTags) return `Use at most ${VAULT_LIMITS.maxTags} tags and keywords each.`;
    if (list.some((value) => value.length > VAULT_LIMITS.tag)) return `Tags and keywords must be at most ${VAULT_LIMITS.tag} characters.`;
  }
  return null;
}

function toQuery(params: VaultSearchParams): Record<string, string> {
  const out: Record<string, string> = { ordering: "-updated_at" };
  const pairs: Array<[string, string]> = [
    ["q", params.query],
    ["keyword", params.keyword],
    ["file_type", params.fileType],
    ["team", params.team],
    ["project", params.project],
    ["version", params.version],
    ["status", params.status],
  ];
  for (const [key, value] of pairs) {
    const trimmed = value.trim().slice(0, VAULT_LIMITS.param);
    if (trimmed) out[key] = trimmed;
  }
  return out;
}

const filePath = (id: string, suffix = "") => `/api/vault/files/${encodeURIComponent(id)}/${suffix}`;

// ─── Public service ───────────────────────────────────────────────────────────

export async function fetchRecentVaultFiles(): Promise<VaultFile[]> {
  const { data } = await apiClient.get<VaultFileListApi>("/api/vault/files/", {
    params: { ordering: "-updated_at" },
  });
  return data.results.map(mapVaultFile);
}

export async function searchVaultFiles(params: VaultSearchParams): Promise<VaultFile[]> {
  const { data } = await apiClient.get<VaultFileListApi>("/api/vault/files/", { params: toQuery(params) });
  return data.results.map(mapVaultFile);
}

export async function fetchVaultFilterOptions(): Promise<VaultFilterOptions> {
  const { data } = await apiClient.get<VaultFilterOptionsApi>("/api/vault/filters/");
  return mapFilterOptions(data);
}

export async function checkVaultDuplicates(draft: VaultUploadDraft): Promise<VaultFile[]> {
  const { data } = await apiClient.post<VaultDuplicateCheckApi>("/api/vault/files/duplicates/", {
    file_name: draft.fileName.trim(),
    project: draft.project,
    team: draft.team,
  });
  return data.matches.map(mapVaultFile);
}

/**
 * Multipart upload. Created as pending approval, or WIP when `draft.wip`.
 * `mode: "new_version"` with `replaces` adds a version to that document.
 */
export async function requestVaultUpload(
  draft: VaultUploadDraft,
  mode: VaultUploadMode,
  replaces?: string
): Promise<VaultUploadResultApi> {
  const problem = validateVaultDraft(draft);
  if (problem) throw new Error(problem);
  const form = new FormData();
  form.append("file", draft.file as File);
  form.append("file_name", draft.fileName.trim());
  form.append("team", draft.team);
  form.append("project", draft.project);
  form.append("version", draft.version.trim());
  form.append("wip", draft.wip ? "true" : "false");
  form.append("description", draft.description);
  form.append("mode", mode);
  if (mode === "new_version" && replaces) form.append("replaces", replaces);
  form.append("tags", JSON.stringify(draft.tags));
  form.append("keywords", JSON.stringify(draft.keywords));
  const { data } = await apiClient.post<VaultUploadResultApi>("/api/vault/files/", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function fetchVaultFile(id: string): Promise<VaultFileDetail> {
  const { data } = await apiClient.get<VaultFileDetailApi>(filePath(id));
  return {
    file: mapVaultFile(data.file),
    versions: data.versions.map(mapVersion),
    related: data.related.map(mapVaultFile),
  };
}

export async function fetchVaultApprovals(): Promise<VaultApprovals> {
  const { data } = await apiClient.get<VaultApprovalListApi>("/api/vault/approvals/");
  return { canReview: data.can_review, files: data.results.map(mapVaultFile) };
}

/** Approving makes the file the trusted copy; requesting changes sends it back as WIP. */
export async function reviewVaultUpload(id: string, decision: VaultReviewDecision, note: string): Promise<void> {
  await apiClient.post(`/api/vault/approvals/${encodeURIComponent(id)}/`, {
    decision,
    note: note.slice(0, VAULT_LIMITS.reviewNote),
  });
}

export async function setVaultFileStarred(id: string, starred: boolean): Promise<void> {
  await apiClient.patch(filePath(id), { is_starred: starred });
}

/** Team leads and admins only; the backend answers 403 otherwise. */
export async function deleteVaultFile(id: string): Promise<void> {
  await apiClient.delete(filePath(id));
}

export async function downloadVaultFile(file: Pick<VaultFile, "id" | "fileName">): Promise<void> {
  await downloadFile(filePath(file.id, "download/"), file.fileName || "download");
}
