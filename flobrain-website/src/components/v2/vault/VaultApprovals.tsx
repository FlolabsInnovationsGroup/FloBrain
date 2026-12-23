"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Check, CircleCheck, Eye, Undo2 } from "lucide-react";
import { useId, useState } from "react";
import { fetchVaultApprovals, reviewVaultUpload, vaultKeys } from "@/lib/vault-api";
import type { VaultFile, VaultReviewDecision } from "@/types/vault";
import { FileBadge, StatusPill, VaultErrorState } from "./VaultControls";
import { fileMeta, formatUpdated } from "./vault-format";
import { apiErrorMessage } from "@/lib/api/common";

function ApprovalCard({
  file,
  busy,
  onOpen,
  onReview,
}: {
  file: VaultFile;
  busy: boolean;
  onOpen: (id: string) => void;
  onReview: (file: VaultFile, decision: VaultReviewDecision, note: string) => void;
}) {
  const [asking, setAsking] = useState(false);
  const [note, setNote] = useState("");
  const noteId = useId();

  return (
    <li className="fb-v2-vault-result">
      <div className="fb-v2-vault-result-row">
        <FileBadge extension={file.extension} />
        <span className="fb-v2-vault-result-text">
          <span className="fb-v2-vault-result-name">{file.fileName}</span>
          <span className="fb-v2-vault-result-meta">
            {fileMeta(file)} · Uploaded by {file.uploadedBy} · {formatUpdated(file.uploadedAt)}
          </span>
        </span>
        <span className="fb-v2-vault-result-version">{file.version}</span>
        <StatusPill status={file.status} />
      </div>
      <div className="fb-v2-vault-approval-body">
        {file.description ? <p className="fb-v2-vault-description">{file.description}</p> : null}
        {asking ? (
          <form
            className="fb-v2-vault-approval-note"
            onSubmit={(event) => {
              event.preventDefault();
              if (note.trim()) onReview(file, "request_changes", note.trim());
            }}
          >
            <label htmlFor={noteId} className="fb-v2-vault-field-label">
              What needs to change?
            </label>
            <textarea
              id={noteId}
              className="fb-v2-vault-field fb-v2-vault-textarea"
              data-size="small"
              value={note}
              maxLength={2000}
              placeholder="Tell the uploader what to fix before you approve it."
              onChange={(event) => setNote(event.target.value)}
            />
            <div className="fb-v2-vault-detail-actions" data-plain="">
              <button
                type="button"
                className="fb-v2-vault-btn"
                data-variant="outline"
                onClick={() => setAsking(false)}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="fb-v2-vault-btn"
                data-variant="warning"
                disabled={busy || !note.trim()}
              >
                <Undo2 size={14} aria-hidden="true" />
                Send back
              </button>
            </div>
          </form>
        ) : (
          <div className="fb-v2-vault-detail-actions" data-plain="">
            <button
              type="button"
              className="fb-v2-vault-btn"
              data-variant="primary"
              disabled={busy}
              onClick={() => onReview(file, "approve", "")}
            >
              <Check size={14} aria-hidden="true" />
              Approve
            </button>
            <button
              type="button"
              className="fb-v2-vault-btn"
              data-variant="outline"
              onClick={() => setAsking(true)}
            >
              <Undo2 size={14} aria-hidden="true" />
              Request changes
            </button>
            <button
              type="button"
              className="fb-v2-vault-btn"
              data-variant="outline"
              onClick={() => onOpen(file.id)}
            >
              <Eye size={14} aria-hidden="true" />
              Open file
            </button>
          </div>
        )}
      </div>
    </li>
  );
}

export function VaultApprovals({
  onBack,
  onOpen,
  onReviewed,
}: {
  onBack: () => void;
  onOpen: (id: string) => void;
  onReviewed: (file: VaultFile, decision: VaultReviewDecision) => void;
}) {
  const queryClient = useQueryClient();
  const approvals = useQuery({ queryKey: vaultKeys.approvals, queryFn: fetchVaultApprovals });
  const [reviewError, setReviewError] = useState<string | null>(null);
  const review = useMutation({
    mutationFn: ({
      file,
      decision,
      note,
    }: {
      file: VaultFile;
      decision: VaultReviewDecision;
      note: string;
    }) => reviewVaultUpload(file.id, decision, note),
    onMutate: () => setReviewError(null),
    onError: (error) => {
      setReviewError(apiErrorMessage(error, "Couldn't save the review."));
      void queryClient.invalidateQueries({ queryKey: vaultKeys.approvals });
    },
    onSuccess: (_, { file, decision }) => {
      onReviewed(file, decision);
      void queryClient.invalidateQueries({ queryKey: vaultKeys.all });
    },
  });

  return (
    <>
      <button type="button" className="fb-v2-vault-back" onClick={onBack}>
        <ArrowLeft size={14} aria-hidden="true" />
        Back to FloVault
      </button>
      <section className="fb-v2-vault-section" aria-labelledby="vault-approvals">
        <div className="fb-v2-vault-section-head">
          <h3 id="vault-approvals" className="fb-v2-vault-label">
            Approvals
          </h3>
        </div>
        <p className="fb-v2-vault-description">
          Uploads stay out of search until a lead approves them. Approving a new version marks the
          older one as outdated.
        </p>
        {reviewError ? (
          <p className="fb-v2-vault-notice" data-tone="info" role="alert">
            <span>{reviewError}</span>
          </p>
        ) : null}
        {approvals.isError ? (
          <VaultErrorState onRetry={() => void approvals.refetch()} />
        ) : approvals.isPending ? (
          <ul className="fb-v2-vault-results" aria-busy="true" aria-label="Loading approvals">
            {Array.from({ length: 2 }, (_, index) => (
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
        ) : approvals.data.files.length === 0 ? (
          <div className="fb-v2-vault-state" data-tone="success">
            <span className="fb-v2-vault-state-icon">
              <CircleCheck size={22} aria-hidden="true" />
            </span>
            <p className="fb-v2-vault-state-title">Nothing waiting for approval.</p>
            <p className="fb-v2-vault-state-text">
              New uploads will show here for a lead to review.
            </p>
          </div>
        ) : (
          <ul className="fb-v2-vault-results">
            {approvals.data.files.map((file) => (
              <ApprovalCard
                key={file.id}
                file={file}
                busy={review.isPending}
                onOpen={onOpen}
                onReview={(item, decision, note) => review.mutate({ file: item, decision, note })}
              />
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
