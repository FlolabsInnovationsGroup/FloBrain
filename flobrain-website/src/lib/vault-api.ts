/**
 * FloVault service layer.
 *
 * The page talks only to the functions below. They return mock data today,
 * shaped like the expected API (see `src/types/vault.ts`). To connect the
 * backend, replace each mock body with the `apiClient` call written above it;
 * the mappers and the page stay as they are.
 */

import { VAULT_MOCK_FILES, VAULT_MOCK_FILTERS, mockVersions } from "./vault-mock";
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

// ─── Mock backend (remove when the API exists) ────────────────────────────────

const MOCK_LATENCY_MS = 350;
const STOP_WORDS = new Set([
  "a",
  "an",
  "and",
  "the",
  "for",
  "of",
  "or",
  "to",
  "in",
  "on",
  "find",
  "locate",
  "newest",
  "latest",
  "show",
  "me",
  "all",
  "page",
  "file",
  "files",
]);

function wait<T>(value: T): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(value), MOCK_LATENCY_MS));
}

export function searchTerms(text: string): string[] {
  return text
    .toLowerCase()
    .split(/[^a-z0-9/]+/)
    .filter((word) => word.length > 1 && !STOP_WORDS.has(word));
}

function haystack(file: VaultFileApi): string {
  return [
    file.title,
    file.file_name,
    file.project,
    file.team,
    file.description,
    ...file.tags,
    ...file.keywords,
  ]
    .join(" ")
    .toLowerCase();
}

function matchesVersion(fileVersion: string, wanted: string): boolean {
  return fileVersion === wanted || fileVersion.startsWith(`${wanted}.`);
}

export function filterMockFiles(files: VaultFileApi[], params: VaultSearchParams): VaultFileApi[] {
  const queryTerms = searchTerms(params.query);
  const keywordTerms = searchTerms(params.keyword);

  return files.filter((file) => {
    if (file.status === "pending") return false;
    const text = haystack(file);
    if (queryTerms.length > 0 && !queryTerms.some((term) => text.includes(term))) return false;
    if (keywordTerms.length > 0 && !keywordTerms.every((term) => text.includes(term))) return false;
    if (params.fileType && file.file_type !== params.fileType) return false;
    if (params.team && file.team !== params.team) return false;
    if (params.project && file.project !== params.project) return false;
    if (params.version && !matchesVersion(file.version, params.version)) return false;
    if (params.status && file.status !== params.status) return false;
    return true;
  });
}

/** Shares a meaningful title word with the upload, in the same project. */
export function findMockDuplicates(files: VaultFileApi[], draft: VaultUploadDraft): VaultFileApi[] {
  const draftTerms = new Set(searchTerms(draft.fileName).filter((term) => !/^v\d/.test(term)));
  if (draftTerms.size === 0) return [];

  return files
    .filter((file) => file.project === draft.project && file.status !== "pending")
    .map((file) => ({
      file,
      shared: searchTerms(file.title).filter((term) => draftTerms.has(term)).length,
    }))
    .filter(({ shared }) => shared > 0)
    .sort((a, b) => b.shared - a.shared)
    .slice(0, 3)
    .map(({ file }) => file);
}

function byNewest(a: VaultFileApi, b: VaultFileApi): number {
  return b.updated_at.localeCompare(a.updated_at);
}

// ─── Public service ───────────────────────────────────────────────────────────

/** `GET /api/vault/files/?ordering=-updated_at` */
export async function fetchRecentVaultFiles(): Promise<VaultFile[]> {
  // const { data } = await apiClient.get<VaultFileListApi>("/api/vault/files/", { params: { ordering: "-updated_at" } });
  const inVault = VAULT_MOCK_FILES.filter((file) => file.status !== "pending");
  const data: VaultFileListApi = await wait({
    count: inVault.length,
    results: inVault.sort(byNewest),
  });
  return data.results.map(mapVaultFile);
}

/** `GET /api/vault/files/?q=&keyword=&file_type=&team=&project=&version=&status=` */
export async function searchVaultFiles(params: VaultSearchParams): Promise<VaultFile[]> {
  // const { data } = await apiClient.get<VaultFileListApi>("/api/vault/files/", { params: toQuery(params) });
  const results = filterMockFiles(VAULT_MOCK_FILES, params);
  const data: VaultFileListApi = await wait({ count: results.length, results });
  return data.results.map(mapVaultFile);
}

/** `GET /api/vault/filters/` */
export async function fetchVaultFilterOptions(): Promise<VaultFilterOptions> {
  // const { data } = await apiClient.get<VaultFilterOptionsApi>("/api/vault/filters/");
  const data: VaultFilterOptionsApi = await wait(VAULT_MOCK_FILTERS);
  return mapFilterOptions(data);
}

/** `POST /api/vault/files/duplicates/` with `{ file_name, project, team }` */
export async function checkVaultDuplicates(draft: VaultUploadDraft): Promise<VaultFile[]> {
  // const { data } = await apiClient.post<VaultDuplicateCheckApi>("/api/vault/files/duplicates/", { file_name: draft.fileName, project: draft.project, team: draft.team });
  const data: VaultDuplicateCheckApi = await wait({
    matches: findMockDuplicates(VAULT_MOCK_FILES, draft),
  });
  return data.matches.map(mapVaultFile);
}

/**
 * `POST /api/vault/files/` (multipart: file + metadata). The file is created
 * as pending approval. `mode: "new_version"` with `replaces` adds a version.
 */
export async function requestVaultUpload(
  draft: VaultUploadDraft,
  mode: VaultUploadMode,
  replaces?: string
): Promise<VaultUploadResultApi> {
  // const form = new FormData(); ... return (await apiClient.post<VaultUploadResultApi>("/api/vault/files/", form)).data;
  const now = new Date().toISOString();
  const extension = draft.originalFileName.includes(".")
    ? draft.originalFileName.slice(draft.originalFileName.lastIndexOf("."))
    : "";
  const id = `upload-${Date.now()}`;
  VAULT_MOCK_FILES.push({
    id,
    title: draft.fileName,
    file_name: `${draft.fileName}${extension}`,
    file_type: extension ? extension.slice(1).toUpperCase() : "File",
    team: draft.team,
    project: draft.project,
    version: draft.version,
    status: "pending",
    size_bytes: draft.sizeBytes,
    is_starred: false,
    uploaded_by: "You",
    document_owner: "You",
    uploaded_at: now,
    updated_at: now,
    tags: draft.tags,
    keywords: draft.keywords,
    description:
      mode === "new_version" && replaces
        ? `${draft.description} (New version of ${replaces}.)`.trim()
        : draft.description,
    download_url: null,
    can_remove: false,
    superseded_by: null,
    review_note: null,
  });
  return wait({ id, status: "pending_approval" });
}

/** `GET /api/vault/files/:id/` */
export async function fetchVaultFile(id: string): Promise<VaultFileDetail> {
  // const { data } = await apiClient.get<VaultFileDetailApi>(`/api/vault/files/${id}/`);
  const file = VAULT_MOCK_FILES.find((item) => item.id === id);
  if (!file) throw new Error(`Vault file ${id} not found`);
  const tags = new Set(file.tags);
  const related = VAULT_MOCK_FILES.filter(
    (item) =>
      item.id !== file.id &&
      item.status !== "pending" &&
      item.project === file.project &&
      (item.team === file.team || item.tags.some((tag) => tags.has(tag)))
  ).slice(0, 3);
  const data: VaultFileDetailApi = await wait({ file, versions: mockVersions(file), related });
  return {
    file: mapVaultFile(data.file),
    versions: data.versions.map(mapVersion),
    related: data.related.map(mapVaultFile),
  };
}

/** `GET /api/vault/approvals/` */
export async function fetchVaultApprovals(): Promise<VaultApprovals> {
  // const { data } = await apiClient.get<VaultApprovalListApi>("/api/vault/approvals/");
  const pending = VAULT_MOCK_FILES.filter((file) => file.status === "pending").sort(byNewest);
  const data: VaultApprovalListApi = await wait({
    can_review: true,
    count: pending.length,
    results: pending,
  });
  return { canReview: data.can_review, files: data.results.map(mapVaultFile) };
}

/**
 * `POST /api/vault/approvals/:id/` with `{ decision, note }`. Approving makes
 * the file the trusted copy; requesting changes sends it back as WIP.
 */
export async function reviewVaultUpload(
  id: string,
  decision: VaultReviewDecision,
  note: string
): Promise<void> {
  // await apiClient.post(`/api/vault/approvals/${id}/`, { decision, note });
  const file = VAULT_MOCK_FILES.find((item) => item.id === id);
  if (file) {
    file.status = decision === "approve" ? "approved" : "wip";
    file.review_note = decision === "request_changes" ? note : null;
    file.updated_at = new Date().toISOString();
  }
  await wait(undefined);
}

/** `PATCH /api/vault/files/:id/` with `{ is_starred }` */
export async function setVaultFileStarred(id: string, starred: boolean): Promise<void> {
  // await apiClient.patch(`/api/vault/files/${id}/`, { is_starred: starred });
  const file = VAULT_MOCK_FILES.find((item) => item.id === id);
  if (file) file.is_starred = starred;
  await wait(undefined);
}
