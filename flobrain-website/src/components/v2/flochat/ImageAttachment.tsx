"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Download, X } from "lucide-react";
import { useState } from "react";
import { useObjectUrl } from "@/hooks/useObjectUrl";
import { chatAttachmentPath, chatKeys, fetchChatImageBlob, type ChatAttachment } from "@/lib/api/chat";
import { apiErrorMessage, downloadFile } from "@/lib/api/common";
import { AttachmentChip } from "./AttachmentChip";

/**
 * Inline thumbnail for a raster image attachment, fetched with the user's
 * token as a Blob (the download endpoint needs auth, so a plain <img src>
 * can't load it). Click to view it larger. Falls back to the file chip if
 * the image can't be loaded.
 */
export function ImageAttachment({ roomId, attachment }: { roomId: number; attachment: ChatAttachment }) {
  const [open, setOpen] = useState(false);
  const [broken, setBroken] = useState(false);
  const image = useQuery({
    queryKey: chatKeys.imageBlob(roomId, attachment.id),
    queryFn: () => fetchChatImageBlob(roomId, attachment),
    staleTime: Infinity,
    gcTime: 5 * 60_000,
    retry: 1,
  });
  const url = useObjectUrl(image.data);
  const download = useMutation({
    mutationFn: () => downloadFile(chatAttachmentPath(roomId, attachment.id), attachment.name),
  });

  if (image.isError || broken) return <AttachmentChip roomId={roomId} attachment={attachment} />;

  return (
    <li className="fb-flochat-image">
      <Dialog.Root open={open} onOpenChange={setOpen}>
        <Dialog.Trigger asChild>
          <button
            type="button"
            className="fb-flochat-image-thumb"
            aria-label={`View ${attachment.name}`}
            disabled={!url}
          >
            {url ? (
              // eslint-disable-next-line @next/next/no-img-element -- blob: URL, not optimisable by next/image
              <img src={url} alt={attachment.name} onError={() => setBroken(true)} />
            ) : (
              <span className="fb-flochat-muted">Loading image…</span>
            )}
          </button>
        </Dialog.Trigger>
        <Dialog.Portal>
          <Dialog.Overlay className="fb-flochat-overlay" />
          <Dialog.Content className="fb-flochat-dialog fb-flochat-lightbox" aria-describedby={undefined}>
            <div className="fb-flochat-dialog-head">
              <Dialog.Title className="fb-flochat-attachment-name">{attachment.name}</Dialog.Title>
              <div className="fb-flochat-row">
                <button
                  type="button"
                  className="fb-flochat-icon-btn"
                  aria-label={`Download ${attachment.name}`}
                  disabled={download.isPending}
                  onClick={() => download.mutate()}
                >
                  <Download size={14} aria-hidden="true" />
                </button>
                <Dialog.Close className="fb-flochat-icon-btn" aria-label="Close image">
                  <X size={14} aria-hidden="true" />
                </Dialog.Close>
              </div>
            </div>
            {url ? (
              // eslint-disable-next-line @next/next/no-img-element -- blob: URL
              <img className="fb-flochat-lightbox-img" src={url} alt={attachment.name} />
            ) : null}
            {download.isError ? (
              <p className="fb-flochat-error" role="alert">
                {apiErrorMessage(download.error, "Download failed.")}
              </p>
            ) : null}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
      <span className="fb-flochat-muted">
        {attachment.name} · {attachment.size_label}
      </span>
    </li>
  );
}
