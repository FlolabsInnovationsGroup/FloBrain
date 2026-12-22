"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { X } from "lucide-react";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import { ShellImage } from "@/components/v2/ShellImage";
import { useTypingNotifier } from "@/hooks/useTypingNotifier";
import {
  applyIncomingMessage,
  CHAT_ATTACHMENT_ACCEPT,
  CHAT_MAX_ATTACHMENTS,
  CHAT_MESSAGE_MAX_LENGTH,
  sendChatMessage,
  uploadChatAttachment,
  validateChatAttachment,
  type ChatAttachment,
} from "@/lib/api/chat";
import { apiErrorMessage } from "@/lib/api/common";

type PendingUpload = {
  key: string;
  name: string;
  status: "uploading" | "done" | "error";
  progress: number;
  attachment?: ChatAttachment;
  error?: string;
};

type ChatComposerProps = {
  roomId: number;
  roomLabel: string;
  /** Sends over the socket; returns false when the socket is down (REST is used instead). */
  sendOverSocket: (content: string, attachmentIds: number[]) => boolean;
  /** Typing start/stop over the socket; false when the socket is down. */
  sendTyping?: (active: boolean) => boolean;
  socketError: string | null;
  onDismissSocketError: () => void;
  disabled?: boolean;
};

let uploadSeq = 0;
const noTyping = () => false;

export function ChatComposer({
  roomId,
  roomLabel,
  sendOverSocket,
  sendTyping = noTyping,
  socketError,
  onDismissSocketError,
  disabled,
}: ChatComposerProps) {
  const messageId = useId();
  const queryClient = useQueryClient();
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const [draft, setDraft] = useState("");
  const [uploads, setUploads] = useState<PendingUpload[]>([]);
  const [localError, setLocalError] = useState<string | null>(null);
  const typing = useTypingNotifier(sendTyping);

  useEffect(() => {
    const field = fieldRef.current;
    if (!field) return;
    field.style.height = "auto";
    field.style.height = `${field.scrollHeight}px`;
  }, [draft]);

  const upload = useMutation({
    mutationFn: (input: { file: File; key: string }) =>
      uploadChatAttachment(roomId, input.file, (progress) =>
        setUploads((current) => current.map((u) => (u.key === input.key ? { ...u, progress } : u)))
      ),
  });

  const restSend = useMutation({
    mutationFn: (input: { content: string; attachment_ids: number[] }) => sendChatMessage(roomId, input),
    onSuccess: (message) => applyIncomingMessage(queryClient, roomId, message),
  });

  function onAttach(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    setLocalError(null);
    let count = uploads.length;
    for (const file of files) {
      const problem = validateChatAttachment(file);
      if (problem) {
        setLocalError(problem);
        continue;
      }
      if (count >= CHAT_MAX_ATTACHMENTS) {
        setLocalError(`At most ${CHAT_MAX_ATTACHMENTS} attachments per message.`);
        break;
      }
      count += 1;
      uploadSeq += 1;
      const key = `upload-${uploadSeq}`;
      setUploads((current) => [...current, { key, name: file.name, status: "uploading", progress: 0 }]);
      upload
        .mutateAsync({ file, key })
        .then((attachment) =>
          setUploads((current) =>
            current.map((u) => (u.key === key ? { ...u, status: "done", progress: 1, attachment } : u))
          )
        )
        .catch((error: unknown) =>
          setUploads((current) =>
            current.map((u) =>
              u.key === key ? { ...u, status: "error", error: apiErrorMessage(error, "Upload failed.") } : u
            )
          )
        );
    }
  }

  function removeUpload(key: string) {
    setUploads((current) => current.filter((u) => u.key !== key));
  }

  const ready = uploads.filter((u) => u.status === "done" && u.attachment);
  const uploading = uploads.some((u) => u.status === "uploading");
  const text = draft.trim();
  const tooLong = text.length > CHAT_MESSAGE_MAX_LENGTH;
  const canSend = !disabled && !uploading && !tooLong && !restSend.isPending && (text.length > 0 || ready.length > 0);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSend) return;
    const ids = ready.map((u) => (u.attachment as ChatAttachment).id);
    setLocalError(null);
    onDismissSocketError();
    typing.stop();
    const reset = () => {
      setDraft("");
      setUploads((current) => current.filter((u) => u.status === "uploading"));
    };
    if (sendOverSocket(text, ids)) {
      reset();
      return;
    }
    restSend.mutate({ content: text, attachment_ids: ids }, { onSuccess: reset });
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey) return;
    event.preventDefault();
    if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
    event.currentTarget.form?.requestSubmit();
  }

  const error =
    localError ??
    (restSend.isError ? apiErrorMessage(restSend.error, "Message not sent.") : null) ??
    socketError ??
    (tooLong ? `Messages can be at most ${CHAT_MESSAGE_MAX_LENGTH} characters.` : null);

  return (
    <div className="fb-flochat-composer-wrap">
      {uploads.length > 0 ? (
        <ul className="fb-flochat-uploads" aria-label="Attachments to send">
          {uploads.map((u) => (
            <li key={u.key} className={u.status === "error" ? "fb-flochat-upload is-error" : "fb-flochat-upload"}>
              <span className="fb-flochat-attachment-name">{u.name}</span>
              <span className="fb-flochat-muted">
                {u.status === "uploading"
                  ? `Uploading ${Math.round(u.progress * 100)}%`
                  : u.status === "error"
                    ? u.error
                    : u.attachment?.size_label}
              </span>
              <button
                type="button"
                className="fb-flochat-icon-btn"
                aria-label={`Remove ${u.name}`}
                onClick={() => removeUpload(u.key)}
              >
                <X size={12} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {error ? (
        <p className="fb-flochat-error" role="alert">
          {error}
        </p>
      ) : null}
      <form className="fb-v2-chat-composer" onSubmit={onSubmit}>
        <label className="fb-v2-chat-attach">
          <ShellImage src="/v2/chat/icon-attach.svg" width={15.8426} height={18.3496} alt="" />
          <input
            type="file"
            multiple
            accept={CHAT_ATTACHMENT_ACCEPT}
            aria-label="Attach files"
            disabled={disabled}
            onChange={onAttach}
          />
        </label>
        <label className="sr-only" htmlFor={messageId}>
          Message
        </label>
        <textarea
          ref={fieldRef}
          id={messageId}
          rows={1}
          placeholder={`Message ${roomLabel}...`}
          value={draft}
          autoComplete="off"
          disabled={disabled}
          onChange={(event) => {
            setDraft(event.target.value);
            if (event.target.value.trim()) typing.onInput();
            else typing.stop();
          }}
          onKeyDown={onKeyDown}
        />
        <button type="submit" className="fb-v2-chat-send" aria-label="Send message" disabled={!canSend}>
          <ShellImage src="/v2/chat/button-send.svg" width={49.7683} height={45} alt="" />
        </button>
      </form>
    </div>
  );
}
