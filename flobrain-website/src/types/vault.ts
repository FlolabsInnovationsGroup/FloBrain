/**
 * FloVault types.
 *
 * `*Api` types are the expected backend payloads (snake_case, DRF style).
 * The camelCase types are what the UI renders. `src/lib/vault-api.ts` maps
 * one to the other, so only that file changes when the real endpoint lands.
 */

export type VaultFileStatus = "wip" | "approved";

/** One file record, as `GET /api/vault/files/` is expected to return it. */
export type VaultFileApi = {
  id: string;
  title: string;
  file_name: string;
  file_type: string;
  team: string;
  project: string;
  version: string;
  status: VaultFileStatus;
  size_bytes: number | null;
  is_starred: boolean;
  uploaded_by: string;
  document_owner: string;
  uploaded_at: string;
  updated_at: string;
  tags: string[];
  keywords: string[];
  description: string;
  download_url: string | null;
  /** True when the current user may delete it (leadership only). */
  can_remove: boolean;
};

/** DRF-style list envelope. */
export type VaultFileListApi = {
  count: number;
  results: VaultFileApi[];
};

/** `GET /api/vault/filters/`: values for the Custom Search dropdowns. */
export type VaultFilterOptionsApi = {
  file_types: string[];
  teams: string[];
  projects: string[];
  versions: string[];
  statuses: VaultFileStatus[];
};

/** `POST /api/vault/files/duplicates/`: files that look like the new upload. */
export type VaultDuplicateCheckApi = {
  matches: VaultFileApi[];
};

/** `POST /api/vault/files/`: the upload is created as a pending approval. */
export type VaultUploadResultApi = {
  id: string;
  status: "pending_approval";
};

export type VaultFile = {
  id: string;
  title: string;
  fileName: string;
  extension: string;
  fileType: string;
  team: string;
  project: string;
  version: string;
  status: VaultFileStatus;
  sizeBytes: number | null;
  starred: boolean;
  uploadedBy: string;
  documentOwner: string;
  uploadedAt: string;
  updatedAt: string;
  tags: string[];
  keywords: string[];
  description: string;
  downloadUrl: string | null;
  canRemove: boolean;
};

export type VaultFilters = {
  keyword: string;
  fileType: string;
  team: string;
  project: string;
  version: string;
  status: "" | VaultFileStatus;
};

/** What the page sends to search: the AI query plus Custom Search filters. */
export type VaultSearchParams = VaultFilters & {
  query: string;
};

export type VaultFilterOptions = {
  fileTypes: string[];
  teams: string[];
  projects: string[];
  versions: string[];
  statuses: VaultFileStatus[];
};

export type VaultUploadDraft = {
  fileName: string;
  originalFileName: string;
  sizeBytes: number | null;
  project: string;
  team: string;
  version: string;
  wip: boolean;
  tags: string[];
  keywords: string[];
  description: string;
};

/** How the person chose to save an upload that looks like an existing file. */
export type VaultUploadMode = "new" | "new_version";
