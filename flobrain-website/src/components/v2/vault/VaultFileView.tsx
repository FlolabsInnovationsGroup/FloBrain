"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, CircleAlert, CircleCheck, Download, ExternalLink, File, Lock, Star, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { safeHttpUrl } from "@/lib/api/masterclasses";
import { fetchVaultFile, vaultKeys } from "@/lib/vault-api";
import type { VaultFile } from "@/types/vault";
import { FileBadge, StatusPill, VaultErrorState } from "./VaultControls";
import { STATUS_LABEL, fileMeta, formatLongDate, formatSize, formatUpdated } from "./vault-format";

export type FileSection = "preview" | "history";

function UpToDate({ file, onOpen }: { file: VaultFile; onOpen: (id: string) => void }) {
  if (file.status === "outdated") {
    return (
      <p className="fb-v2-vault-freshness" data-tone="outdated">
        <CircleAlert size={13} aria-hidden="true" />
        Outdated. A newer version replaced this file.
        {file.supersededBy ? (
          <button
            type="button"
            className="fb-v2-vault-inline-link"
            onClick={() => onOpen(file.supersededBy!)}
          >
            Open the current version
          </button>
        ) : null}
      </p>
    );
  }
  if (file.status === "approved") {
    return (
      <p className="fb-v2-vault-freshness" data-tone="current">
        <CircleCheck size={13} aria-hidden="true" />
        Up to date. This is the approved copy.
      </p>
    );
  }
  return (
    <p className="fb-v2-vault-freshness" data-tone="draft">
      <CircleAlert size={13} aria-hidden="true" />
      {file.status === "pending"
        ? "Awaiting approval. Don't treat it as final yet."
        : "Work in progress. Check with the owner before you rely on it."}
    </p>
  );
}

function Preview({ file }: { file: VaultFile }) {
  return (
    <div className="fb-v2-vault-preview" aria-label={`Preview of ${file.fileName}`} role="img">
      <div className="fb-v2-vault-preview-sheet" aria-hidden="true">
        <span className="fb-v2-vault-preview-type">
          <File size={28} strokeWidth={1.5} />
          {file.extension || "FILE"}
        </span>
        <span className="fb-v2-vault-preview-line" data-w="70" />
        <span className="fb-v2-vault-preview-line" data-w="90" />
        <span className="fb-v2-vault-preview-line" data-w="55" />
        <span className="fb-v2-vault-preview-block" />
        <span className="fb-v2-vault-preview-line" data-w="80" />
        <span className="fb-v2-vault-preview-line" data-w="40" />
      </div>
      <p className="fb-v2-vault-preview-note">
        {file.downloadUrl ? "Download the file to view it." : "This entry links to an external file."}
      </p>
    </div>
  );
}

export function VaultFileView({
  id,
  section,
  onBack,
  onOpen,
  onToggleStar,
  onDownload,
  onDelete,
  deleting = false,
}: {
  id: string;
  section: FileSection;
  onBack: () => void;
  onOpen: (id: string, section?: FileSection) => void;
  onToggleStar: (file: VaultFile) => void;
  onDownload: (file: VaultFile) => void;
  onDelete?: (file: VaultFile) => void;
  deleting?: boolean;
}) {
  const [confirmDelete, setConfirmDelete] = useState(false);
  const detail = useQuery({ queryKey: vaultKeys.file(id), queryFn: () => fetchVaultFile(id) });
  const historyRef = useRef<HTMLElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (!detail.isSuccess) return;
    if (section === "history") historyRef.current?.scrollIntoView({ block: "start" });
    else headingRef.current?.focus();
  }, [detail.isSuccess, section, id]);

  const back = (
    <button type="button" className="fb-v2-vault-back" onClick={onBack}>
      <ArrowLeft size={14} aria-hidden="true" />
      Back to FloVault
    </button>
  );

  if (detail.isError) {
    return (
      <>
        {back}
        <VaultErrorState onRetry={() => void detail.refetch()} />
      </>
    );
  }

  if (detail.isPending) {
    return (
      <>
        {back}
        <div className="fb-v2-vault-file" aria-busy="true" aria-label="Loading file">
          <div className="fb-v2-vault-file-head">
            <span className="fb-v2-vault-skeleton" data-shape="badge" />
            <span className="fb-v2-vault-result-text">
              <span className="fb-v2-vault-skeleton" data-shape="title" />
              <span className="fb-v2-vault-skeleton" data-shape="meta" />
            </span>
          </div>
          <div className="fb-v2-vault-file-grid">
            <span className="fb-v2-vault-skeleton" data-shape="preview" />
            <span className="fb-v2-vault-skeleton" data-shape="preview" />
          </div>
        </div>
      </>
    );
  }

  const { file, versions, related } = detail.data;
  const facts: Array<[string, string, string?]> = [
    ["File type", file.fileType],
    ["Version", file.version],
    ["Project", file.project],
    ["Team", file.team],
    ["Document owner", file.documentOwner],
    ["Uploaded by", file.uploadedBy],
    ["Upload date", formatLongDate(file.uploadedAt)],
    ["Last updated", formatLongDate(file.updatedAt)],
    ["Approval status", STATUS_LABEL[file.status], file.status],
    ["Size", formatSize(file.sizeBytes) ?? "Linked file"],
  ];

  return (
    <>
      {back}
      <article className="fb-v2-vault-file" aria-labelledby="vault-file-title">
        <div className="fb-v2-vault-file-head">
          <FileBadge extension={file.extension} />
          <span className="fb-v2-vault-result-text">
            <h3
              id="vault-file-title"
              ref={headingRef}
              tabIndex={-1}
              className="fb-v2-vault-file-title"
            >
              {file.fileName}
            </h3>
            <span className="fb-v2-vault-result-meta">{fileMeta(file)}</span>
          </span>
          <span className="fb-v2-vault-result-version">{file.version}</span>
          <StatusPill status={file.status} />
          <button
            type="button"
            className="fb-v2-vault-star"
            aria-pressed={file.starred}
            aria-label={file.starred ? `Unstar ${file.title}` : `Star ${file.title}`}
            onClick={() => onToggleStar(file)}
          >
            <Star size={15} aria-hidden="true" fill={file.starred ? "currentColor" : "none"} />
          </button>
          {file.downloadUrl ? (
            <button
              type="button"
              className="fb-v2-vault-btn"
              data-variant="primary"
              onClick={() => onDownload(file)}
            >
              <Download size={14} aria-hidden="true" />
              Download
            </button>
          ) : safeHttpUrl(file.linkUrl) ? (
            <a
              className="fb-v2-vault-btn"
              data-variant="primary"
              href={safeHttpUrl(file.linkUrl) ?? undefined}
              target="_blank"
              rel="noopener noreferrer"
            >
              <ExternalLink size={14} aria-hidden="true" />
              Open link
            </a>
          ) : null}
          {file.canRemove && onDelete ? (
            confirmDelete ? (
              <span className="fb-v2-vault-detail-actions" data-plain="" role="group" aria-label="Confirm removal">
                <button
                  type="button"
                  className="fb-v2-vault-btn"
                  data-variant="outline"
                  disabled={deleting}
                  onClick={() => setConfirmDelete(false)}
                >
                  Keep
                </button>
                <button
                  type="button"
                  className="fb-v2-vault-btn"
                  data-variant="primary"
                  disabled={deleting}
                  onClick={() => onDelete(file)}
                >
                  {deleting ? "Removing…" : `Remove ${file.version}`}
                </button>
              </span>
            ) : (
              <button
                type="button"
                className="fb-v2-vault-btn"
                data-variant="outline"
                onClick={() => setConfirmDelete(true)}
              >
                <Trash2 size={14} aria-hidden="true" />
                Remove
              </button>
            )
          ) : null}
        </div>

        <UpToDate file={file} onOpen={(next) => onOpen(next)} />
        {file.reviewNote ? (
          <p className="fb-v2-vault-freshness" data-tone="draft">
            <CircleAlert size={13} aria-hidden="true" />
            Changes requested: {file.reviewNote}
          </p>
        ) : null}

        <div className="fb-v2-vault-file-grid">
          <Preview file={file} />
          <div className="fb-v2-vault-file-info">
            <dl className="fb-v2-vault-facts" data-cols="2">
              {facts.map(([term, value, tone]) => (
                <div key={term}>
                  <dt>{term}</dt>
                  <dd data-status={tone}>{value}</dd>
                </div>
              ))}
            </dl>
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
            <div>
              <p className="fb-v2-vault-detail-label">Notes</p>
              <p className="fb-v2-vault-description">{file.description || "No notes yet."}</p>
            </div>
          </div>
        </div>

        <section ref={historyRef} className="fb-v2-vault-section" aria-labelledby="vault-history">
          <h4 id="vault-history" className="fb-v2-vault-label">
            Version history
          </h4>
          <div className="fb-v2-vault-table-scroll">
            <table className="fb-v2-vault-table" data-variant="history">
              <thead>
                <tr>
                  <th scope="col">Version</th>
                  <th scope="col">Status</th>
                  <th scope="col">Updated by</th>
                  <th scope="col">Date</th>
                  <th scope="col">What changed</th>
                </tr>
              </thead>
              <tbody>
                {versions.map((version, index) => (
                  <tr key={version.version} aria-current={index === 0 ? "true" : undefined}>
                    <th scope="row">
                      {version.version}
                      {index === 0 && file.status !== "outdated" ? (
                        <span className="fb-v2-vault-current">Current</span>
                      ) : null}
                    </th>
                    <td>
                      <StatusPill status={version.status} />
                    </td>
                    <td>{version.updatedBy}</td>
                    <td>
                      <time dateTime={version.updatedAt}>{formatUpdated(version.updatedAt)}</time>
                    </td>
                    <td className="fb-v2-vault-wrap">{version.changeNote}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="fb-v2-vault-section" aria-labelledby="vault-related">
          <h4 id="vault-related" className="fb-v2-vault-label">
            Related files
          </h4>
          {related.length === 0 ? (
            <p className="fb-v2-vault-description">No related files in this project yet.</p>
          ) : (
            <ul className="fb-v2-vault-results">
              {related.map((item) => (
                <li key={item.id} className="fb-v2-vault-result">
                  <button
                    type="button"
                    className="fb-v2-vault-result-row fb-v2-vault-row-button"
                    onClick={() => onOpen(item.id)}
                  >
                    <FileBadge extension={item.extension} />
                    <span className="fb-v2-vault-result-text">
                      <span className="fb-v2-vault-result-name">{item.fileName}</span>
                      <span className="fb-v2-vault-result-meta">{fileMeta(item)}</span>
                    </span>
                    <span className="fb-v2-vault-result-version">{item.version}</span>
                    <StatusPill status={item.status} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        {file.canRemove ? null : (
          <p className="fb-v2-vault-restricted" data-align="start">
            <Lock size={12} aria-hidden="true" />
            Removal restricted to leadership
          </p>
        )}
      </article>
    </>
  );
}
