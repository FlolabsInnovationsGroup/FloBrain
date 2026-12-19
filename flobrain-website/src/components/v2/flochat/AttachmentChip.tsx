"use client";

import { useMutation } from "@tanstack/react-query";
import { Download, FileText, ImageIcon } from "lucide-react";
import { apiErrorMessage, downloadFile } from "@/lib/api/common";
import { chatAttachmentPath, type ChatAttachment } from "@/lib/api/chat";

export function AttachmentChip({ roomId, attachment }: { roomId: number; attachment: ChatAttachment }) {
  const download = useMutation({
    mutationFn: () => downloadFile(chatAttachmentPath(roomId, attachment.id), attachment.name),
  });
  const Icon = attachment.kind === "image" ? ImageIcon : FileText;
  return (
    <li className="fb-flochat-attachment">
      <Icon size={16} aria-hidden="true" />
      <span className="fb-flochat-attachment-name">{attachment.name}</span>
      <span className="fb-flochat-muted">{attachment.size_label}</span>
      <button
        type="button"
        className="fb-flochat-icon-btn"
        aria-label={`Download ${attachment.name}`}
        disabled={download.isPending}
        onClick={() => download.mutate()}
      >
        <Download size={14} aria-hidden="true" />
      </button>
      {download.isError ? (
        <span className="fb-flochat-error" role="alert">
          {apiErrorMessage(download.error, "Download failed.")}
        </span>
      ) : null}
    </li>
  );
}
