"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Download, FileText, Paperclip, X } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import {
  chatKeys,
  chatResourceDownloadPath,
  fetchChatResource,
  fetchChatResources,
  fetchOwnDocuments,
  fetchOwnFiles,
  linkChatResource,
  unlinkChatResource,
  type ChatResource,
} from "@/lib/api/chat";
import { formatMessageTime } from "./ChatThread";
import { apiErrorMessage, apiErrorStatus, downloadFile } from "@/lib/api/common";

type ResourcesPanelProps = {
  roomId: number;
  myId: string | null;
  isAdmin: boolean;
  onClose: () => void;
};

function downloadErrorMessage(error: unknown): string {
  return apiErrorStatus(error) === 404
    ? "This file is no longer available."
    : apiErrorMessage(error, "Download failed.");
}

/** Downloads a linked library file through the room (any member may). */
function useResourceDownload(roomId: number) {
  return useMutation({
    mutationFn: (resource: { id: number; name: string }) =>
      downloadFile(chatResourceDownloadPath(roomId, resource.id), resource.name),
  });
}

function ResourceDetail({ roomId, resourceId, onBack }: { roomId: number; resourceId: number; onBack: () => void }) {
  const detail = useQuery({
    queryKey: chatKeys.resource(roomId, resourceId),
    queryFn: () => fetchChatResource(roomId, resourceId),
  });
  const download = useResourceDownload(roomId);
  return (
    <div className="fb-flochat-resource-detail">
      <button type="button" className="fb-flochat-btn" onClick={onBack}>
        <ArrowLeft size={14} aria-hidden="true" /> Back
      </button>
      {detail.isPending ? (
        <p className="fb-flochat-muted">Loading…</p>
      ) : detail.isError ? (
        <p className="fb-flochat-error" role="alert">
          {apiErrorMessage(detail.error, "Could not open this document.")}
        </p>
      ) : (
        <>
          <h4>{detail.data.title}</h4>
          {detail.data.document ? (
            // Plain text only: document content is never rendered as HTML.
            <p className="fb-flochat-doc-body">{detail.data.document.content || "This document is empty."}</p>
          ) : detail.data.attachment ? (
            <>
              <p className="fb-flochat-muted">
                File: {detail.data.attachment.name}
                {detail.data.attachment.size !== null ? ` (${Math.ceil(detail.data.attachment.size / 1024)} KB)` : ""}
              </p>
              <button
                type="button"
                className="fb-flochat-btn"
                disabled={download.isPending}
                onClick={() =>
                  detail.data.attachment &&
                  download.mutate({ id: detail.data.id, name: detail.data.attachment.name })
                }
              >
                <Download size={14} aria-hidden="true" /> {download.isPending ? "Downloading…" : "Download"}
              </button>
              {download.isError ? (
                <p className="fb-flochat-error" role="alert">
                  {downloadErrorMessage(download.error)}
                </p>
              ) : null}
            </>
          ) : null}
        </>
      )}
    </div>
  );
}

export function ResourcesPanel({ roomId, myId, isAdmin, onClose }: ResourcesPanelProps) {
  const queryClient = useQueryClient();
  const pickId = useId();
  const filePickId = useId();
  const [openId, setOpenId] = useState<number | null>(null);
  const [docId, setDocId] = useState("");
  const [fileId, setFileId] = useState("");

  const resources = useQuery({
    queryKey: chatKeys.resources(roomId),
    queryFn: () => fetchChatResources(roomId),
  });
  const ownDocs = useQuery({ queryKey: chatKeys.ownDocs(), queryFn: fetchOwnDocuments, staleTime: 60_000 });
  const ownFiles = useQuery({ queryKey: chatKeys.ownFiles(), queryFn: fetchOwnFiles, staleTime: 60_000 });
  const download = useResourceDownload(roomId);

  const link = useMutation({
    mutationFn: (target: { document_id: number } | { attachment_id: number }) => linkChatResource(roomId, target),
    onSuccess: (resource, target) => {
      queryClient.setQueryData<ChatResource[]>(chatKeys.resources(roomId), (list) =>
        list && !list.some((r) => r.id === resource.id) ? [resource, ...list] : list
      );
      void queryClient.invalidateQueries({ queryKey: chatKeys.resources(roomId) });
      if ("document_id" in target) setDocId("");
      else setFileId("");
    },
  });

  const unlink = useMutation({
    mutationFn: (resourceId: number) => unlinkChatResource(roomId, resourceId),
    onSuccess: (_data, resourceId) => {
      queryClient.setQueryData<ChatResource[]>(chatKeys.resources(roomId), (list) =>
        list?.filter((r) => r.id !== resourceId)
      );
    },
  });

  const linkedDocIds = new Set(
    (resources.data ?? []).filter((r) => r.resource_type === "document").map((r) => r.target_id)
  );
  const linkable = (ownDocs.data ?? []).filter((doc) => !linkedDocIds.has(doc.id));
  const linkedFileIds = new Set(
    (resources.data ?? []).filter((r) => r.resource_type === "attachment").map((r) => r.target_id)
  );
  const linkableFiles = (ownFiles.data ?? []).filter((file) => !linkedFileIds.has(file.id));

  function onLink(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = Number(docId);
    if (!Number.isInteger(id) || id < 1 || link.isPending) return;
    link.mutate({ document_id: id });
  }

  function onLinkFile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = Number(fileId);
    if (!Number.isInteger(id) || id < 1 || link.isPending) return;
    link.mutate({ attachment_id: id });
  }

  return (
    <aside className="fb-flochat-panel" aria-label="Linked docs">
      <div className="fb-flochat-panel-head">
        <h3>Linked docs</h3>
        <button type="button" className="fb-flochat-icon-btn" aria-label="Close linked docs" onClick={onClose}>
          <X size={14} aria-hidden="true" />
        </button>
      </div>

      {openId !== null ? (
        <ResourceDetail roomId={roomId} resourceId={openId} onBack={() => setOpenId(null)} />
      ) : (
        <>
          <form className="fb-flochat-field" onSubmit={onLink}>
            <label htmlFor={pickId}>Link one of your docs</label>
            <div className="fb-flochat-row">
              <select
                id={pickId}
                value={docId}
                disabled={ownDocs.isPending || linkable.length === 0}
                onChange={(event) => setDocId(event.target.value)}
              >
                <option value="">
                  {ownDocs.isPending
                    ? "Loading your docs…"
                    : ownDocs.isError
                      ? "Could not load your docs"
                      : linkable.length === 0
                        ? "No docs to link"
                        : "Choose a doc"}
                </option>
                {linkable.map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.title || "Untitled"}
                  </option>
                ))}
              </select>
              <button type="submit" className="fb-flochat-btn fb-flochat-btn-primary" disabled={!docId || link.isPending}>
                Link
              </button>
            </div>
          </form>

          <form className="fb-flochat-field" onSubmit={onLinkFile}>
            <label htmlFor={filePickId}>Link a file</label>
            <div className="fb-flochat-row">
              <select
                id={filePickId}
                value={fileId}
                disabled={ownFiles.isPending || linkableFiles.length === 0}
                onChange={(event) => setFileId(event.target.value)}
              >
                <option value="">
                  {ownFiles.isPending
                    ? "Loading your files…"
                    : ownFiles.isError
                      ? "Could not load your files"
                      : linkableFiles.length === 0
                        ? "No files to link"
                        : "Choose a file"}
                </option>
                {linkableFiles.map((file) => (
                  <option key={file.id} value={file.id}>
                    {file.name || "Untitled file"}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                className="fb-flochat-btn fb-flochat-btn-primary"
                disabled={!fileId || link.isPending}
              >
                Link
              </button>
            </div>
          </form>

          {link.isError || unlink.isError ? (
            <p className="fb-flochat-error" role="alert">
              {apiErrorMessage(link.error ?? unlink.error)}
            </p>
          ) : null}
          {download.isError ? (
            <p className="fb-flochat-error" role="alert">
              {downloadErrorMessage(download.error)}
            </p>
          ) : null}

          {resources.isPending ? (
            <p className="fb-flochat-muted">Loading linked docs…</p>
          ) : resources.isError ? (
            <div className="fb-flochat-state" role="alert">
              <p className="fb-flochat-error">{apiErrorMessage(resources.error, "Could not load linked docs.")}</p>
              <button type="button" className="fb-flochat-btn" onClick={() => void resources.refetch()}>
                Try again
              </button>
            </div>
          ) : resources.data.length === 0 ? (
            <p className="fb-flochat-muted">No docs or files linked to this conversation yet.</p>
          ) : (
            <ul className="fb-flochat-resources" aria-label="Linked docs list">
              {resources.data.map((resource) => {
                const Icon = resource.resource_type === "document" ? FileText : Paperclip;
                const canRemove = isAdmin || (resource.added_by !== null && resource.added_by.id === myId);
                return (
                  <li key={resource.id} className="fb-flochat-resource">
                    <button type="button" className="fb-flochat-resource-open" onClick={() => setOpenId(resource.id)}>
                      <Icon size={14} aria-hidden="true" />
                      <span className="fb-flochat-person-id">
                        <span className="fb-flochat-person-name">{resource.title || "Untitled"}</span>
                        <span className="fb-flochat-muted">
                          {resource.added_by ? `Linked by ${resource.added_by.name}` : "Linked"} ·{" "}
                          {formatMessageTime(resource.created_at)}
                        </span>
                      </span>
                    </button>
                    {resource.resource_type === "attachment" ? (
                      <button
                        type="button"
                        className="fb-flochat-icon-btn"
                        aria-label={`Download ${resource.title || "file"}`}
                        disabled={download.isPending}
                        onClick={() => download.mutate({ id: resource.id, name: resource.title || "file" })}
                      >
                        <Download size={14} aria-hidden="true" />
                      </button>
                    ) : null}
                    {canRemove ? (
                      <button
                        type="button"
                        className="fb-flochat-icon-btn"
                        aria-label={`Unlink ${resource.title || "doc"}`}
                        disabled={unlink.isPending}
                        onClick={() => unlink.mutate(resource.id)}
                      >
                        <X size={14} aria-hidden="true" />
                      </button>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          )}
        </>
      )}
    </aside>
  );
}
