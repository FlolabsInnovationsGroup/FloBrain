"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { File, TriangleAlert, X } from "lucide-react";
import type { VaultFile, VaultUploadDraft, VaultUploadMode } from "@/types/vault";
import { FileBadge, StatusPill } from "./VaultControls";
import { fileMeta } from "./vault-format";

export function VaultDuplicateDialog({
  open,
  draft,
  matches,
  submitting,
  onCancel,
  onCancelUpload,
  onConfirm,
}: {
  open: boolean;
  draft: VaultUploadDraft;
  matches: VaultFile[];
  submitting: boolean;
  onCancel: () => void;
  onCancelUpload: () => void;
  onConfirm: (mode: VaultUploadMode) => void;
}) {
  const count = matches.length;
  const uploadingMeta = [draft.project, draft.team, draft.version].filter(Boolean).join(" · ");

  return (
    <Dialog.Root open={open} onOpenChange={(next) => (next ? undefined : onCancel())}>
      <Dialog.Portal>
        <Dialog.Overlay className="fb-v2-vault-overlay" />
        <Dialog.Content className="fb-v2-vault-dialog">
          <div className="fb-v2-vault-dialog-head">
            <span className="fb-v2-vault-dialog-icon" aria-hidden="true">
              <TriangleAlert size={16} />
            </span>
            <div>
              <Dialog.Title className="fb-v2-vault-dialog-title">
                Similar file already exists
              </Dialog.Title>
              <Dialog.Description className="fb-v2-vault-dialog-text">
                {`${count} ${count === 1 ? "file" : "files"} in ${draft.project} ${count === 1 ? "looks" : "look"} similar to “${draft.fileName}”. Review before adding.`}
              </Dialog.Description>
            </div>
            <Dialog.Close className="fb-v2-vault-dialog-close" aria-label="Close">
              <X size={16} aria-hidden="true" />
            </Dialog.Close>
          </div>

          <div className="fb-v2-vault-dialog-body">
            <p className="fb-v2-vault-label">You&apos;re uploading</p>
            <div className="fb-v2-vault-uploading">
              <File size={14} aria-hidden="true" />
              <span className="fb-v2-vault-result-name">{draft.originalFileName}</span>
              <span className="fb-v2-vault-result-meta">{uploadingMeta}</span>
            </div>

            <p className="fb-v2-vault-label">Similar files in the vault</p>
            <ul className="fb-v2-vault-results">
              {matches.map((file) => (
                <li key={file.id} className="fb-v2-vault-result">
                  <div className="fb-v2-vault-result-row" data-compact="">
                    <FileBadge extension={file.extension} />
                    <span className="fb-v2-vault-result-text">
                      <span className="fb-v2-vault-result-name">{file.fileName}</span>
                      <span className="fb-v2-vault-result-meta">{fileMeta(file)}</span>
                    </span>
                    <span className="fb-v2-vault-result-version">{file.version}</span>
                    <StatusPill status={file.status} />
                  </div>
                </li>
              ))}
            </ul>
          </div>

          <div className="fb-v2-vault-dialog-foot">
            <button type="button" className="fb-v2-vault-link-btn" onClick={onCancelUpload}>
              Cancel upload
            </button>
            <button
              type="button"
              className="fb-v2-vault-btn"
              data-variant="outline"
              disabled={submitting}
              onClick={() => onConfirm("new")}
            >
              Upload as new
            </button>
            <button
              type="button"
              className="fb-v2-vault-btn"
              data-variant="primary"
              disabled={submitting}
              onClick={() => onConfirm("new_version")}
            >
              Upload as updated version
            </button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
