"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  ArrowRight,
  Check,
  Copy,
  FileText,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import type { AssistantContent, ChatMessage } from "./chatTypes";
import { formatMessageTime } from "./chatTime";

type ChatThreadProps = {
  messages: ChatMessage[];
  pending?: boolean;
  onFollowUp?: (prompt: string) => void;
  onFeedback?: (messageId: string, rating: "up" | "down") => Promise<void>;
};

function contentAsText(content: AssistantContent): string {
  const lines = [content.heading, ...content.paragraphs];

  content.points?.forEach((point, index) => {
    lines.push(`${index + 1}. ${point.title}: ${point.body}`);
  });

  return lines.filter(Boolean).join("\n");
}

function AssistantMessage({
  message,
  onFollowUp,
  onFeedback,
}: {
  message: ChatMessage;
  onFollowUp?: (prompt: string) => void;
  onFeedback?: (messageId: string, rating: "up" | "down") => Promise<void>;
}) {
  const [copied, setCopied] = useState(false);
  const [selectedRating, setSelectedRating] = useState<"up" | "down" | null>(null);
  const [feedbackPending, setFeedbackPending] = useState(false);
  const [feedbackError, setFeedbackError] = useState<string | null>(null);

  const content = message.content;
  const markdown = message.markdown;

  if (!content && markdown === undefined) return null;

  async function copy() {
    const text = content ? contentAsText(content) : (markdown ?? "");

    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  async function handleFeedback(rating: "up" | "down") {
    if (!onFeedback || feedbackPending) return;

    setFeedbackPending(true);
    setFeedbackError(null);

    try {
      await onFeedback(message.id, rating);
      setSelectedRating(rating);
    } catch {
      setFeedbackError("Couldn't save your feedback. Please try again.");
    } finally {
      setFeedbackPending(false);
    }
  }

  return (
    <li className="fb-v2-chat-answer">
      <p className="fb-v2-chat-author">
        FloBrain{" "}
        <span className="fb-v2-chat-time">
          · {formatMessageTime(message.sentAt)}
        </span>
      </p>

      {markdown !== undefined ? (
        <div className="fb-v2-chat-markdown">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {markdown}
          </ReactMarkdown>
        </div>
      ) : null}

      {content?.heading ? (
        <h3 className="fb-v2-chat-answer-heading">{content.heading}</h3>
      ) : null}

      {content?.paragraphs.map((paragraph) => (
        <p key={paragraph}>{paragraph}</p>
      ))}

      {content?.points?.length ? (
        <ol className="fb-v2-chat-points">
          {content.points.map((point, index) => (
            <li key={point.title} className="fb-v2-chat-point">
              <span className="fb-v2-chat-point-num">
                {String(index + 1).padStart(2, "0")}
              </span>
              <div>
                <p className="fb-v2-chat-point-title">{point.title}</p>
                <p className="fb-v2-chat-point-body">{point.body}</p>
              </div>
            </li>
          ))}
        </ol>
      ) : null}

      <div className="fb-v2-chat-actions">
        <button type="button" className="fb-v2-chat-tool" onClick={copy}>
          {copied ? (
            <Check size={16} strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <Copy size={16} strokeWidth={1.75} aria-hidden="true" />
          )}
          {copied ? "Copied" : "Copy"}
        </button>

        {onFeedback ? (
          <>
            <button
              type="button"
              className="fb-v2-chat-tool"
              aria-label="Helpful"
              aria-pressed={selectedRating === "up"}
              disabled={feedbackPending}
              onClick={() => void handleFeedback("up")}
            >
              <ThumbsUp
                size={16}
                strokeWidth={1.75}
                fill={selectedRating === "up" ? "currentColor" : "none"}
                aria-hidden="true"
              />
              Helpful
            </button>

            <button
              type="button"
              className="fb-v2-chat-tool"
              aria-label="Not helpful"
              aria-pressed={selectedRating === "down"}
              disabled={feedbackPending}
              onClick={() => void handleFeedback("down")}
            >
              <ThumbsDown
                size={16}
                strokeWidth={1.75}
                fill={selectedRating === "down" ? "currentColor" : "none"}
                aria-hidden="true"
              />
              Not helpful
            </button>
          </>
        ) : null}

        {content?.followUp && onFollowUp ? (
          <button
            type="button"
            className="fb-v2-chat-followup"
            onClick={() => onFollowUp(content.followUp ?? "")}
          >
            {content.followUp}
            <ArrowRight size={12} aria-hidden="true" />
          </button>
        ) : null}
      </div>

      {feedbackError ? (
        <p className="fb-v2-chat-error" role="alert">
          {feedbackError}
        </p>
      ) : null}
    </li>
  );
}

export function ChatThread({
  messages,
  pending = false,
  onFollowUp,
  onFeedback,
}: ChatThreadProps) {
  const endRef = useRef<HTMLLIElement>(null);

  // The thread scrolls inside the chat panel, so keep the newest message in view.
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messages.length, pending]);

  return (
    <ol className="fb-v2-chat-thread" aria-live="polite">
      {messages.map((message) =>
        message.author === "user" ? (
          <li key={message.id} className="fb-v2-chat-msg-user">
            <p className="fb-v2-chat-author">
              You{" "}
              <span className="fb-v2-chat-time">
                · {formatMessageTime(message.sentAt)}
              </span>
            </p>

            <div className="fb-v2-chat-bubble">
              {message.attachment ? (
                <span className="fb-v2-chat-attachment">
                  <FileText size={12} aria-hidden="true" />
                  {message.attachment.name}
                </span>
              ) : null}
              <div>{message.text}</div>
            </div>
          </li>
        ) : (
          <AssistantMessage
            key={message.id}
            message={message}
            onFollowUp={onFollowUp}
            onFeedback={onFeedback}
          />
        )
      )}

      {pending ? (
        <li className="fb-v2-chat-loading" role="status">
          <p className="fb-v2-chat-author">FloBrain</p>
          <span className="fb-v2-chat-loading-row">
            <span className="fb-v2-chat-loading-dots" aria-hidden="true">
              <span className="fb-v2-chat-loading-dot animate-pulse" />
              <span className="fb-v2-chat-loading-dot animate-pulse" />
              <span className="fb-v2-chat-loading-dot animate-pulse" />
            </span>
            Thinking…
          </span>
        </li>
      ) : null}

      <li ref={endRef} aria-hidden="true" className="fb-v2-chat-thread-end" />
    </ol>
  );
}