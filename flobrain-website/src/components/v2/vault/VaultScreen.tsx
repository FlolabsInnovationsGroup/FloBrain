"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleCheck, Download, Lock, Search, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import {
  checkVaultDuplicates,
  deleteVaultFile,
  downloadVaultFile,
  fetchRecentVaultFiles,
  fetchVaultApprovals,
  fetchVaultFilterOptions,
  requestVaultUpload,
  searchVaultFiles,
  setVaultFileStarred,
  validateVaultDraft,
  vaultKeys,
} from "@/lib/vault-api";
import { safeHttpUrl } from "@/lib/api/masterclasses";
import type {
  VaultFile,
  VaultFilters,
  VaultSearchParams,
  VaultUploadDraft,
  VaultUploadMode,
} from "@/types/vault";
import { VaultApprovals } from "./VaultApprovals";
import { VaultDuplicateDialog } from "./VaultDuplicateDialog";
import { VaultFileView, type FileSection } from "./VaultFileView";
import { VaultHowTo } from "./VaultHowTo";
import { VaultErrorState, VaultSection, VaultSelect } from "./VaultControls";
import {
  EmptyVault,
  NoResults,
  RecentFilesTable,
  ResultList,
  type FileAction,
} from "./VaultResults";
import { EMPTY_DRAFT, UploadBar, UploadForm } from "./VaultUpload";
import { EMPTY_FILTERS, STATUS_LABEL } from "./vault-format";
import { apiErrorMessage } from "@/lib/api/common";

/** `?preview=` lets reviewers see each state without a backend. */
export type VaultPreview = "loading" | "error" | "empty" | null;

const RECENT_LIMIT = 7;
const AI_PLACEHOLDER =
  "Find the newest Figma wireframe for the Wearables page OR Locate the newest prototype for the intern dashboard";

const FILTER_LABELS: Record<keyof VaultFilters, string> = {
  keyword: "Keyword",
  fileType: "File Type",
  team: "Teams",
  project: "Project",
  version: "Version",
  status: "Status",
};

type VaultView =
  | { kind: "home" }
  | { kind: "file"; id: string; section: FileSection }
  | { kind: "approvals" };

function hasFilters(filters: VaultFilters): boolean {
  return Object.values(filters).some((value) => value !== "");
}

/** Keep a toggled star visible in every cached list without a refetch. */
function patchStar(list: VaultFile[] | undefined, id: string, starred: boolean) {
  return list?.map((file) => (file.id === id ? { ...file, starred } : file));
}

export function VaultScreen({ preview = null }: { preview?: VaultPreview }) {
  const router = useRouter();
  const queryClient = useQueryClient();

  const [queryText, setQueryText] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [filters, setFilters] = useState<VaultFilters>(EMPTY_FILTERS);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());
  const [showAllRecent, setShowAllRecent] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [draft, setDraft] = useState<VaultUploadDraft>(EMPTY_DRAFT);
  const [duplicates, setDuplicates] = useState<VaultFile[]>([]);
  const [notice, setNotice] = useState<{ tone: "info" | "success"; text: string } | null>(null);
  const [view, setView] = useState<VaultView>({ kind: "home" });
  const [showHelp, setShowHelp] = useState(false);

  const searchParams: VaultSearchParams = useMemo(
    () => ({ ...filters, query: submittedQuery }),
    [filters, submittedQuery]
  );
  const searching = submittedQuery !== "" || hasFilters(filters);
  const live = preview === null;

  const recent = useQuery({
    queryKey: vaultKeys.recent,
    queryFn: fetchRecentVaultFiles,
    enabled: live,
  });
  const options = useQuery({
    queryKey: vaultKeys.filters,
    queryFn: fetchVaultFilterOptions,
    enabled: preview !== "error",
    staleTime: Infinity,
  });
  const results = useQuery({
    queryKey: vaultKeys.search(searchParams),
    queryFn: () => searchVaultFiles(searchParams),
    enabled: live && searching,
  });

  const approvals = useQuery({
    queryKey: vaultKeys.approvals,
    queryFn: fetchVaultApprovals,
    enabled: live,
  });

  const star = useMutation({
    mutationFn: (file: VaultFile) => setVaultFileStarred(file.id, !file.starred),
    onMutate: (file) => {
      const next = !file.starred;
      queryClient.setQueriesData<VaultFile[]>({ queryKey: vaultKeys.all }, (list) =>
        Array.isArray(list) ? patchStar(list, file.id, next) : list
      );
    },
    onError: () => queryClient.invalidateQueries({ queryKey: vaultKeys.all }),
  });

  const duplicateCheck = useMutation({ mutationFn: checkVaultDuplicates });
  const upload = useMutation({
    mutationFn: ({ mode, replaces }: { mode: VaultUploadMode; replaces?: string }) =>
      requestVaultUpload(draft, mode, replaces),
    onSuccess: (result, { mode }) => {
      setNotice({
        tone: "success",
        text:
          result.status === "wip"
            ? `${draft.fileName} was saved to the vault as work in progress.`
            : mode === "new_version"
              ? `${draft.fileName} was sent for approval as a new version. A lead reviews it under Approvals.`
              : `${draft.fileName} was sent for approval. A lead reviews it under Approvals.`,
      });
      closeUpload();
      void queryClient.invalidateQueries({ queryKey: vaultKeys.all });
    },
    onError: (error) => {
      setDuplicates([]);
      setNotice({ tone: "info", text: apiErrorMessage(error, "The upload failed. Please try again.") });
    },
  });

  const download = useMutation({
    mutationFn: async (files: VaultFile[]) => {
      for (const file of files) await downloadVaultFile(file);
    },
    onError: (error) =>
      setNotice({ tone: "info", text: apiErrorMessage(error, "The download failed. Please try again.") }),
  });

  const remove = useMutation({
    mutationFn: (file: VaultFile) => deleteVaultFile(file.id),
    onSuccess: (_, file) => {
      setNotice({ tone: "success", text: `${file.fileName} was removed from the vault.` });
      setSelected((current) => {
        const next = new Set(current);
        next.delete(file.id);
        return next;
      });
      setView({ kind: "home" });
      queryClient.removeQueries({ queryKey: vaultKeys.file(file.id) });
      void queryClient.invalidateQueries({ queryKey: vaultKeys.all });
    },
    onError: (error) =>
      setNotice({ tone: "info", text: apiErrorMessage(error, "The file couldn't be removed.") }),
  });

  // ─── Handlers ───────────────────────────────────────────────────────────────

  function setFilter(key: keyof VaultFilters, value: string) {
    setFilters((current) => ({ ...current, [key]: value }));
    setExpandedId(null);
  }

  function clearSearch() {
    setQueryText("");
    setSubmittedQuery("");
    setFilters(EMPTY_FILTERS);
    setExpandedId(null);
  }

  function reset() {
    clearSearch();
    closeUpload();
    setSelected(new Set());
    setShowAllRecent(false);
    setNotice(null);
    setShowHelp(false);
    setView({ kind: "home" });
  }

  function openFile(id: string, section: FileSection = "preview") {
    setNotice(null);
    setView({ kind: "file", id, section });
  }

  /** Stored files download with the session token; link uploads open the link. */
  function downloadFiles(files: VaultFile[]) {
    setNotice(null);
    const stored = files.filter((file) => file.downloadUrl);
    const links = files.filter((file) => !file.downloadUrl);
    if (links.length === 1 && stored.length === 0) {
      const href = safeHttpUrl(links[0].linkUrl);
      if (href) window.open(href, "_blank", "noopener,noreferrer");
      else setNotice({ tone: "info", text: `${links[0].fileName} has no file to download.` });
      return;
    }
    if (links.length > 0) {
      setNotice({
        tone: "info",
        text: `${links.length} linked ${links.length === 1 ? "file has" : "files have"} no download; open ${links.length === 1 ? "it" : "them"} from the file page.`,
      });
    }
    if (stored.length > 0) download.mutate(stored);
  }

  function openUpload() {
    setNotice(null);
    setUploadOpen(true);
  }

  function closeUpload() {
    setUploadOpen(false);
    setDraft(EMPTY_DRAFT);
    setDuplicates([]);
  }

  async function submitUpload() {
    const problem = validateVaultDraft(draft);
    if (problem) {
      setNotice({ tone: "info", text: problem });
      return;
    }
    setNotice(null);
    let matches: VaultFile[];
    try {
      matches = await duplicateCheck.mutateAsync(draft);
    } catch (error) {
      setNotice({ tone: "info", text: apiErrorMessage(error, "Couldn't check for similar files.") });
      return;
    }
    if (matches.length > 0) {
      setDuplicates(matches);
    } else {
      upload.mutate({ mode: "new" });
    }
  }

  function confirmUpload(mode: VaultUploadMode) {
    upload.mutate({ mode, replaces: mode === "new_version" ? duplicates[0]?.id : undefined });
  }

  function onAction(file: VaultFile, action: FileAction) {
    if (action === "download") downloadFiles([file]);
    else openFile(file.id, action === "history" ? "history" : "preview");
  }

  function toggleSelect(id: string) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  // ─── Derived view state ─────────────────────────────────────────────────────

  const resultFiles = results.data ?? [];
  const noResults = searching && results.isSuccess && resultFiles.length === 0;
  const tone = noResults ? "warning" : expandedId ? "success" : "accent";
  const loadError = preview === "error" || recent.isError || (searching && results.isError);
  const recentLoading = preview === "loading" || (live && recent.isPending);
  const recentFiles = preview === "empty" ? [] : (recent.data ?? []);
  const visibleRecent = showAllRecent ? recentFiles : recentFiles.slice(0, RECENT_LIMIT);
  const activeChips = (Object.keys(filters) as Array<keyof VaultFilters>).filter(
    (key) => filters[key]
  );
  const showHeaderLinks = !uploadOpen && !noResults && view.kind === "home";
  const pendingCount = approvals.data?.files.length ?? 0;
  const selectedFiles = recentFiles.filter((file) => selected.has(file.id));

  function retry() {
    if (preview) {
      router.replace("/vault");
      return;
    }
    void queryClient.invalidateQueries({ queryKey: vaultKeys.all });
  }

  // ─── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="fb-v2-vault" data-tone={searching ? tone : undefined}>
      <header className="fb-v2-vault-head">
        <span className="fb-v2-vault-lock" aria-hidden="true">
          <Lock size={18} />
        </span>
        <h2 className="fb-v2-vault-title">FloVault</h2>
        <div className="fb-v2-vault-head-actions">
          <button type="button" className="fb-v2-vault-radio" onClick={reset}>
            Reset
          </button>
          {showHeaderLinks ? (
            <>
              <button
                type="button"
                className="fb-v2-vault-radio"
                onClick={() =>
                  setNotice({
                    tone: "info",
                    text: "The Knowledge Base opens once its page is built.",
                  })
                }
              >
                Knowledge Base
              </button>
              <button
                type="button"
                className="fb-v2-vault-radio"
                aria-expanded={showHelp}
                onClick={() => setShowHelp((value) => !value)}
              >
                How To
              </button>
              {approvals.data?.canReview ? (
                <button
                  type="button"
                  className="fb-v2-vault-radio"
                  onClick={() => {
                    setNotice(null);
                    setView({ kind: "approvals" });
                  }}
                >
                  Approvals
                  {pendingCount > 0 ? (
                    <span className="fb-v2-vault-count" aria-label={`${pendingCount} waiting`}>
                      {pendingCount}
                    </span>
                  ) : null}
                </button>
              ) : null}
            </>
          ) : null}
        </div>
      </header>

      {notice ? (
        <div className="fb-v2-vault-notice" data-tone={notice.tone} role="status">
          {notice.tone === "success" ? <CircleCheck size={14} aria-hidden="true" /> : null}
          <span>{notice.text}</span>
          <button type="button" aria-label="Dismiss" onClick={() => setNotice(null)}>
            <X size={13} aria-hidden="true" />
          </button>
        </div>
      ) : null}

      {showHelp && view.kind === "home" && !uploadOpen ? (
        <VaultHowTo onClose={() => setShowHelp(false)} />
      ) : null}

      {view.kind === "file" ? (
        <VaultFileView
          key={view.id}
          id={view.id}
          section={view.section}
          onBack={() => setView({ kind: "home" })}
          onOpen={openFile}
          onToggleStar={(file) => star.mutate(file)}
          onDownload={(file) => downloadFiles([file])}
          onDelete={(file) => remove.mutate(file)}
          deleting={remove.isPending}
        />
      ) : view.kind === "approvals" ? (
        <VaultApprovals
          onBack={() => setView({ kind: "home" })}
          onOpen={(id) => openFile(id)}
          onReviewed={(file, decision) =>
            setNotice({
              tone: "success",
              text:
                decision === "approve"
                  ? `${file.fileName} is approved and now searchable in the vault.`
                  : `${file.fileName} was sent back to ${file.uploadedBy} with your note.`,
            })
          }
        />
      ) : uploadOpen ? (
        <VaultSection label="Vault Upload">
          <UploadForm
            draft={draft}
            options={options.data}
            submitting={duplicateCheck.isPending || upload.isPending}
            onChange={setDraft}
            onCancel={closeUpload}
            onSubmit={() => void submitUpload()}
          />
        </VaultSection>
      ) : (
        <>
          <VaultSection label="FloVault.ai">
            <form
              role="search"
              className="fb-v2-vault-ai"
              onSubmit={(event) => {
                event.preventDefault();
                setSubmittedQuery(queryText.trim());
                setExpandedId(null);
              }}
            >
              <div className="fb-v2-vault-ai-field" data-active={submittedQuery ? "" : undefined}>
                <Search size={15} aria-hidden="true" />
                <input
                  aria-label="Ask FloVault.ai"
                  placeholder={AI_PLACEHOLDER}
                  value={queryText}
                  onChange={(event) => setQueryText(event.target.value)}
                />
                {queryText ? (
                  <button
                    type="button"
                    aria-label="Clear search"
                    onClick={() => {
                      setQueryText("");
                      setSubmittedQuery("");
                    }}
                  >
                    <X size={14} aria-hidden="true" />
                  </button>
                ) : null}
              </div>
              <button type="submit" className="fb-v2-vault-btn" data-variant="primary">
                <Search size={14} aria-hidden="true" />
                Search
              </button>
            </form>
          </VaultSection>

          <VaultSection label="Custom Search">
            <div className="fb-v2-vault-filters">
              <input
                className="fb-v2-vault-field"
                aria-label="File name or keywords"
                placeholder="Enter file name or keywords"
                value={filters.keyword}
                data-active={filters.keyword ? "" : undefined}
                onChange={(event) => setFilter("keyword", event.target.value)}
              />
              <VaultSelect
                label="File type"
                placeholder="File Type"
                value={filters.fileType}
                options={options.data?.fileTypes ?? []}
                disabled={options.isPending}
                onChange={(value) => setFilter("fileType", value)}
              />
              <VaultSelect
                label="Team"
                placeholder="Teams"
                value={filters.team}
                options={options.data?.teams ?? []}
                disabled={options.isPending}
                onChange={(value) => setFilter("team", value)}
              />
              <VaultSelect
                label="Project"
                placeholder="Project"
                value={filters.project}
                options={options.data?.projects ?? []}
                disabled={options.isPending}
                onChange={(value) => setFilter("project", value)}
              />
              <VaultSelect
                label="Version"
                placeholder="Version"
                value={filters.version}
                options={options.data?.versions ?? []}
                disabled={options.isPending}
                onChange={(value) => setFilter("version", value)}
              />
              <VaultSelect
                label="Status"
                placeholder="Status"
                value={filters.status}
                options={options.data?.statuses ?? []}
                format={(value) => STATUS_LABEL[value as keyof typeof STATUS_LABEL] ?? value}
                disabled={options.isPending}
                onChange={(value) => setFilter("status", value)}
              />
            </div>
          </VaultSection>

          {loadError ? (
            <VaultErrorState onRetry={retry} />
          ) : searching ? (
            <section className="fb-v2-vault-section" aria-label="Search results">
              <div className="fb-v2-vault-found">
                <p aria-live="polite">
                  {results.isPending
                    ? "Searching…"
                    : `${resultFiles.length} ${resultFiles.length === 1 ? "file" : "files"} found`}
                </p>
                {activeChips.length > 0 ? (
                  <ul className="fb-v2-vault-chips" aria-label="Active filters">
                    {activeChips.map((key) => (
                      <li key={key} className="fb-v2-vault-chip">
                        {key === "status"
                          ? STATUS_LABEL[filters.status as keyof typeof STATUS_LABEL]
                          : filters[key]}
                        <button
                          type="button"
                          aria-label={`Remove ${FILTER_LABELS[key]} filter`}
                          onClick={() => setFilter(key, "")}
                        >
                          <X size={11} aria-hidden="true" />
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
              {noResults ? (
                <NoResults onClear={clearSearch} />
              ) : (
                <ResultList
                  files={resultFiles}
                  loading={results.isPending}
                  expandedId={expandedId}
                  onToggleExpand={(id) => setExpandedId((current) => (current === id ? null : id))}
                  onToggleStar={(file) => star.mutate(file)}
                  onAction={onAction}
                />
              )}
            </section>
          ) : null}

          <VaultSection label="Vault Upload">
            <UploadBar onOpen={openUpload} />
          </VaultSection>

          {!searching && !loadError ? (
            <VaultSection
              label="Recent Files"
              action={
                recentFiles.length > RECENT_LIMIT ? (
                  <button
                    type="button"
                    className="fb-v2-vault-viewall"
                    aria-expanded={showAllRecent}
                    onClick={() => setShowAllRecent((value) => !value)}
                  >
                    {showAllRecent ? "Show less" : "View all"}
                  </button>
                ) : null
              }
            >
              {selectedFiles.length > 0 ? (
                <div className="fb-v2-vault-selection" role="region" aria-label="Selected files">
                  <p aria-live="polite">
                    {selectedFiles.length} {selectedFiles.length === 1 ? "file" : "files"} selected
                  </p>
                  <button
                    type="button"
                    className="fb-v2-vault-btn"
                    data-variant="primary"
                    disabled={download.isPending}
                    onClick={() => downloadFiles(selectedFiles)}
                  >
                    <Download size={14} aria-hidden="true" />
                    Download
                  </button>
                  <button
                    type="button"
                    className="fb-v2-vault-btn"
                    data-variant="outline"
                    onClick={() => setSelected(new Set())}
                  >
                    Clear selection
                  </button>
                </div>
              ) : null}
              {!recentLoading && recentFiles.length === 0 ? (
                <EmptyVault />
              ) : (
                <RecentFilesTable
                  onOpen={(id) => openFile(id)}
                  files={visibleRecent}
                  loading={recentLoading}
                  selected={selected}
                  onToggleSelect={toggleSelect}
                  onToggleStar={(file) => star.mutate(file)}
                />
              )}
            </VaultSection>
          ) : null}
        </>
      )}

      <VaultDuplicateDialog
        open={duplicates.length > 0}
        draft={draft}
        matches={duplicates}
        submitting={upload.isPending}
        onCancel={() => setDuplicates([])}
        onCancelUpload={closeUpload}
        onConfirm={confirmUpload}
      />
    </div>
  );
}
