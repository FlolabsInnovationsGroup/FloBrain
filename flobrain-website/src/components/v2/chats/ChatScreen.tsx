"use client";

import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { AlertCircle, RotateCw } from "lucide-react";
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
  /** Live chats can't take audio yet; mock screens can. */
  acceptsAudio?: boolean;
  /** Load model choices from the live registry for AI chats. */
  modelPicker?: boolean;
  allowChatActions?: boolean;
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
  acceptsAudio = false,
  modelPicker = false,
  allowChatActions = false,
  renderWelcome,
}: ChatScreenProps) {
  const router = useRouter();
  const [notice, setNotice] = useState<string | null>(null);

  const {
    messages,
    loading,
    loadError,
    pending,
    sendError,
    send,
    sendWithModel,
    rename,
    deleteChat,
    retry,
    feedback,
  } = session;

  const started = messages.length > 0;

  function handleSend(submission: ComposerSubmission) {
    if (submission.kind === "audio" && !acceptsAudio) {
      setNotice(VOICE_NOT_READY_MESSAGE);
      return;
    }

    setNotice(null);
    if (sendWithModel) sendWithModel(submissionText(submission), submission.model);
    else send(submissionText(submission));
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
    body = (
      <ChatThread messages={messages} pending={pending} onFollowUp={send} onFeedback={feedback} />
    );
  } else {
    body = renderWelcome?.(send);
  }

  return (
    <div className="fb-v2-chat">
      <ChatHeader
        title={title}
        subtitle={subtitle}
        workspace={workspace}
        onRename={allowChatActions ? rename : undefined}
        onDelete={allowChatActions ? deleteChat : undefined}
      />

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
              <button type="button" className="fb-v2-chat-btn" onClick={retry}>
                <RotateCw size={14} aria-hidden="true" />
                Retry
              </button>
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
        placeholder={composerPlaceholder}
        initialValue={initialPrompt}
        disabled={pending || loading}
        modelPicker={modelPicker}
        onSend={handleSend}
        onAttach={() => router.push("/ai-buddies/document")}
      />
    </div>
  );
}
