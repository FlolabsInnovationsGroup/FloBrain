"use client";

import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { AlertCircle, Pencil, RotateCw } from "lucide-react";
import { ChatComposer, type ComposerSubmission } from "./ChatComposer";
import { ChatHeader } from "./ChatHeader";
import { ChatThread } from "./ChatThread";
import type { ChatSessionState } from "./useChatSession";
import "./ChatViews.css";

export const VOICE_PROMPT_LABEL = "Voice prompt";
export const VOICE_NOT_READY_MESSAGE =
  "Voice prompts aren't connected yet. Type your question instead.";

export function submissionText(submission: ComposerSubmission): string {
  return submission.kind === "audio" ? VOICE_PROMPT_LABEL : submission.text;
}

type ChatScreenProps = {
  title: string;
  subtitle: string;
  workspace?: string;
  composerPlaceholder?: string;
  initialPrompt?: string;
  session: ChatSessionState;
  /** Rendered in the header between the title and the workspace pill. */
  headerTabs?: ReactNode;
  /** Live chats can't take audio yet; mock screens can. */
  acceptsAudio?: boolean;
  /** Shown while the thread is empty; receives `send` so cards can start the chat. */
  renderWelcome?: (send: (text: string) => void) => ReactNode;
};

/** Shared body for New chat, a saved chat and a team room: welcome or thread, then composer. */
export function ChatScreen({
  title,
  subtitle,
  workspace,
  composerPlaceholder,
  initialPrompt,
  session,
  headerTabs,
  acceptsAudio = false,
  renderWelcome,
}: ChatScreenProps) {
  const router = useRouter();
  const [notice, setNotice] = useState<string | null>(null);
  // A new key remounts the composer with the restored prompt in the text box.
  const [draft, setDraft] = useState<{ key: number; text: string } | null>(null);
  const { messages, loading, loadError, pending, sendError, send, retry } = session;
  const { stop, takeFailedPrompt } = session;
  const started = messages.length > 0;

  function restoreDraft(text: string | null) {
    // A voice prompt has no text to edit.
    if (!text || text === VOICE_PROMPT_LABEL) return;
    setDraft((current) => ({ key: (current?.key ?? 0) + 1, text }));
  }

  function handleSend(submission: ComposerSubmission) {
    if (submission.kind === "audio" && !acceptsAudio) {
      setNotice(VOICE_NOT_READY_MESSAGE);
      return;
    }
    setNotice(null);
    send(submissionText(submission));
  }

  let body: ReactNode;
  if (loading) {
    body = (
      <div className="fb-v2-chat-thread" aria-busy="true">
        <div className="fb-v2-chat-skeleton animate-pulse" />
        <div className="fb-v2-chat-skeleton fb-v2-chat-skeleton-wide animate-pulse" />
      </div>
    );
  } else if (loadError) {
    body = (
      <p className="fb-v2-chat-error" role="alert">
        {loadError}
      </p>
    );
  } else if (started) {
    body = <ChatThread messages={messages} pending={pending} onFollowUp={send} />;
  } else {
    body = renderWelcome?.(send);
  }

  return (
    <div className="fb-v2-chat">
      <ChatHeader title={title} subtitle={subtitle} workspace={workspace} tabs={headerTabs} />
      <div
        className={
          started || loading || loadError
            ? "fb-v2-chat-body"
            : "fb-v2-chat-body fb-v2-chat-body-center"
        }
      >
        {body}
        {sendError ? (
          <div className="fb-v2-chat-error-row" role="alert">
            <AlertCircle size={20} strokeWidth={1.75} aria-hidden="true" />
            <div className="fb-v2-chat-error-body">
              <p className="fb-v2-chat-error-title">FloBrain couldn&apos;t answer this time</p>
              <p className="fb-v2-chat-error-text">{sendError}</p>
              <div className="fb-v2-chat-error-actions">
                <button type="button" className="fb-v2-chat-btn" onClick={retry}>
                  <RotateCw size={14} aria-hidden="true" />
                  Retry
                </button>
                {takeFailedPrompt ? (
                  <button
                    type="button"
                    className="fb-v2-chat-btn fb-v2-chat-btn-outline"
                    onClick={() => restoreDraft(takeFailedPrompt())}
                  >
                    <Pencil size={14} aria-hidden="true" />
                    Edit prompt
                  </button>
                ) : null}
              </div>
            </div>
          </div>
        ) : null}
        {notice ? (
          <p className="fb-v2-chat-error" role="status">
            {notice}
          </p>
        ) : null}
      </div>
      <ChatComposer
        key={draft?.key ?? 0}
        placeholder={composerPlaceholder}
        initialValue={draft?.text ?? initialPrompt}
        autoFocus={draft !== null}
        disabled={pending || loading}
        busy={pending}
        onStop={stop ? () => restoreDraft(stop()) : undefined}
        onSend={handleSend}
        onAttach={() => router.push("/chats/document")}
      />
    </div>
  );
}
