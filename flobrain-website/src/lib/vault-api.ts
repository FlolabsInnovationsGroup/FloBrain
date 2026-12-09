/**
 * FloVault service layer.
 *
 * The page talks only to the functions below. They return mock data today,
 * shaped like the expected API (see `src/types/vault.ts`). To connect the
 * backend, replace each mock body with the `apiClient` call written above it;
 * the mappers and the page stay as they are.
 */

import { VAULT_MOCK_FILES, VAULT_MOCK_FILTERS } from "./vault-mock";
import type {
  VaultDuplicateCheckApi,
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
    .filter((file) => file.project === draft.project)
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
  const data: VaultFileListApi = await wait({
    count: VAULT_MOCK_FILES.length,
    results: [...VAULT_MOCK_FILES].sort(byNewest),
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
  void mode;
  void replaces;
  return wait({ id: `upload-${draft.fileName}`, status: "pending_approval" });
}

/** `PATCH /api/vault/files/:id/` with `{ is_starred }` */
export async function setVaultFileStarred(id: string, starred: boolean): Promise<void> {
  // await apiClient.patch(`/api/vault/files/${id}/`, { is_starred: starred });
  const file = VAULT_MOCK_FILES.find((item) => item.id === id);
  if (file) file.is_starred = starred;
  await wait(undefined);
}
