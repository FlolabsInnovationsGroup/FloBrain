"use client";

import { ChevronDown, Download, Eye, History, Lock, Search, Star } from "lucide-react";
import type { VaultFile } from "@/types/vault";
import { FileBadge, StatusPill } from "./VaultControls";
import { STATUS_LABEL, fileMeta, formatLongDate, formatUpdated } from "./vault-format";

type StarProps = {
  file: VaultFile;
  onToggleStar: (file: VaultFile) => void;
};

function StarButton({ file, onToggleStar }: StarProps) {
  return (
    <button
      type="button"
      className="fb-v2-vault-star"
      aria-pressed={file.starred}
      aria-label={file.starred ? `Unstar ${file.title}` : `Star ${file.title}`}
      onClick={() => onToggleStar(file)}
    >
      <Star size={15} aria-hidden="true" fill={file.starred ? "currentColor" : "none"} />
    </button>
  );
}

// ─── Recent files (default view) ──────────────────────────────────────────────

export function RecentFilesTable({
  files,
  loading,
  selected,
  onToggleSelect,
  onToggleStar,
  onOpen,
}: {
  files: VaultFile[];
  loading: boolean;
  selected: ReadonlySet<string>;
  onToggleSelect: (id: string) => void;
  onOpen: (id: string) => void;
  onToggleStar: (file: VaultFile) => void;
}) {
  return (
    <div className="fb-v2-vault-table-scroll">
      <table className="fb-v2-vault-table" aria-busy={loading || undefined}>
        <thead>
          <tr>
            <th scope="col">
              <span className="sr-only">Select</span>
            </th>
            <th scope="col">File name</th>
            <th scope="col">Type</th>
            <th scope="col">Team</th>
            <th scope="col">Project</th>
            <th scope="col">Version</th>
            <th scope="col">Status</th>
            <th scope="col">Updated</th>
            <th scope="col">
              <span className="sr-only">Starred</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {loading
            ? Array.from({ length: 7 }, (_, index) => (
                <tr key={index} aria-hidden="true">
                  {Array.from({ length: 9 }, (__, cell) => (
                    <td key={cell}>
                      <span className="fb-v2-vault-skeleton" data-cell={cell} />
                    </td>
                  ))}
                </tr>
              ))
            : files.map((file) => (
                <tr key={file.id}>
                  <td>
                    <input
                      type="checkbox"
                      className="fb-v2-vault-check"
                      aria-label={`Select ${file.title}`}
                      checked={selected.has(file.id)}
                      onChange={() => onToggleSelect(file.id)}
                    />
                  </td>
                  <th scope="row">
                    <button
                      type="button"
                      className="fb-v2-vault-title-link"
                      onClick={() => onOpen(file.id)}
                    >
                      {file.title}
                    </button>
                  </th>
                  <td>{file.fileType}</td>
                  <td>{file.team}</td>
                  <td>{file.project}</td>
                  <td className="fb-v2-vault-strong">{file.version}</td>
                  <td>
                    <StatusPill status={file.status} />
                  </td>
                  <td>
                    <time dateTime={file.updatedAt}>{formatUpdated(file.updatedAt)}</time>
                  </td>
                  <td>
                    <StarButton file={file} onToggleStar={onToggleStar} />
                  </td>
                </tr>
              ))}
        </tbody>
      </table>
    </div>
  );
}

// ─── Search results ───────────────────────────────────────────────────────────

export type FileAction = "download" | "history" | "preview";

function FileDetails({
  file,
  onAction,
}: {
  file: VaultFile;
  onAction: (file: VaultFile, action: FileAction) => void;
}) {
  const facts: Array<[string, string, string?]> = [
    ["File type", file.fileType],
    ["Version", file.version],
    ["Uploaded by", file.uploadedBy],
    ["Upload date", formatLongDate(file.uploadedAt)],
    ["Project", file.project],
    ["Team", file.team],
    ["Document owner", file.documentOwner],
    ["Stage", STATUS_LABEL[file.status], file.status],
  ];

  return (
    <div className="fb-v2-vault-details">
      <dl className="fb-v2-vault-facts">
        {facts.map(([term, value, tone]) => (
          <div key={term}>
            <dt>{term}</dt>
            <dd data-status={tone}>{value}</dd>
          </div>
        ))}
      </dl>
      <div className="fb-v2-vault-taglists">
        <div>
          <p className="fb-v2-vault-detail-label">Tags</p>
          <ul className="fb-v2-vault-chips" aria-label="Tags">
            {file.tags.map((tag) => (
              <li key={tag} className="fb-v2-vault-chip">
                {tag}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="fb-v2-vault-detail-label">Keywords</p>
          <ul className="fb-v2-vault-chips" aria-label="Keywords">
            {file.keywords.map((keyword) => (
              <li key={keyword} className="fb-v2-vault-chip">
                {keyword}
              </li>
            ))}
          </ul>
        </div>
      </div>
      <div>
        <p className="fb-v2-vault-detail-label">Description</p>
        <p className="fb-v2-vault-description">{file.description}</p>
      </div>
      <div className="fb-v2-vault-detail-actions">
        <button
          type="button"
          className="fb-v2-vault-btn"
          data-variant="primary"
          onClick={() => onAction(file, "download")}
        >
          <Download size={14} aria-hidden="true" />
          Download
        </button>
        <button
          type="button"
          className="fb-v2-vault-btn"
          data-variant="outline"
          onClick={() => onAction(file, "history")}
        >
          <History size={14} aria-hidden="true" />
          Version history
        </button>
        <button
          type="button"
          className="fb-v2-vault-btn"
          data-variant="outline"
          onClick={() => onAction(file, "preview")}
        >
          <Eye size={14} aria-hidden="true" />
          Preview
        </button>
        {file.canRemove ? null : (
          <p className="fb-v2-vault-restricted">
            <Lock size={12} aria-hidden="true" />
            Removal restricted to leadership
          </p>
        )}
      </div>
    </div>
  );
}

export function ResultList({
  files,
  loading,
  expandedId,
  onToggleExpand,
  onToggleStar,
  onAction,
}: {
  files: VaultFile[];
  loading: boolean;
  expandedId: string | null;
  onToggleExpand: (id: string) => void;
  onToggleStar: (file: VaultFile) => void;
  onAction: (file: VaultFile, action: FileAction) => void;
}) {
  if (loading) {
    return (
      <ul className="fb-v2-vault-results" aria-busy="true" aria-label="Loading results">
        {Array.from({ length: 5 }, (_, index) => (
          <li key={index} className="fb-v2-vault-result" aria-hidden="true">
            <div className="fb-v2-vault-result-row">
              <span className="fb-v2-vault-skeleton" data-shape="badge" />
              <span className="fb-v2-vault-result-text">
                <span className="fb-v2-vault-skeleton" data-shape="title" />
                <span className="fb-v2-vault-skeleton" data-shape="meta" />
              </span>
            </div>
          </li>
        ))}
      </ul>
    );
  }

  return (
    <ul className="fb-v2-vault-results">
      {files.map((file) => {
        const expanded = expandedId === file.id;
        const panelId = `vault-file-${file.id}`;
        return (
          <li
            key={file.id}
            className="fb-v2-vault-result"
            data-expanded={expanded ? "" : undefined}
          >
            <div className="fb-v2-vault-result-row">
              <FileBadge extension={file.extension} />
              <span className="fb-v2-vault-result-text">
                <span className="fb-v2-vault-result-name">{file.fileName}</span>
                <span className="fb-v2-vault-result-meta">{fileMeta(file)}</span>
              </span>
              <span className="fb-v2-vault-result-version">{file.version}</span>
              <StatusPill status={file.status} />
              <StarButton file={file} onToggleStar={onToggleStar} />
              <button
                type="button"
                className="fb-v2-vault-expand"
                aria-expanded={expanded}
                aria-controls={panelId}
                aria-label={
                  expanded ? `Hide details for ${file.title}` : `Show details for ${file.title}`
                }
                onClick={() => onToggleExpand(file.id)}
              >
                <ChevronDown size={16} aria-hidden="true" />
              </button>
            </div>
            <div id={panelId} hidden={!expanded}>
              {expanded ? <FileDetails file={file} onAction={onAction} /> : null}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export function NoResults({ onClear }: { onClear: () => void }) {
  return (
    <div className="fb-v2-vault-state" data-tone="warning">
      <span className="fb-v2-vault-state-icon">
        <Search size={22} aria-hidden="true" />
      </span>
      <p className="fb-v2-vault-state-title">No files match your search.</p>
      <p className="fb-v2-vault-state-text">Try a different keyword or clear the filters.</p>
      <button type="button" className="fb-v2-vault-btn" data-variant="warning" onClick={onClear}>
        Clear filters
      </button>
    </div>
  );
}

export function EmptyVault() {
  return (
    <div className="fb-v2-vault-state">
      <span className="fb-v2-vault-state-icon">
        <Lock size={22} aria-hidden="true" />
      </span>
      <p className="fb-v2-vault-state-title">The vault is empty.</p>
      <p className="fb-v2-vault-state-text">
        Approved files will show here. Start a new upload to add the first one.
      </p>
    </div>
  );
}
