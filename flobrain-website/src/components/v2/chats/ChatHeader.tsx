"use client";

import { useState, type FormEvent } from "react";
import { Pencil, Trash2, X, Check } from "lucide-react";

type ChatHeaderProps = {
  title: string;
  subtitle: string;
  workspace?: string;
  onRename?: (title: string) => Promise<void>;
  onDelete?: () => Promise<void>;
};

export function ChatHeader({
  title,
  subtitle,
  workspace = "Private workspace",
  onRename,
  onDelete,
}: ChatHeaderProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(title);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(event: FormEvent) {
    event.preventDefault();
    const nextTitle = draft.trim();
    if (!nextTitle || !onRename) return;
    setBusy(true);
    setError(null);
    try {
      await onRename(nextTitle);
      setEditing(false);
    } catch {
      setError("Couldn’t rename this chat. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!onDelete || !window.confirm("Delete this chat? This can’t be undone.")) return;
    setBusy(true);
    setError(null);
    try {
      await onDelete();
    } catch {
      setError("Couldn’t delete this chat. Try again.");
      setBusy(false);
    }
  }

  return (
    <header className="fb-v2-chat-header">
      <div>
        {editing ? (
          <form onSubmit={save} className="fb-v2-chat-title-edit">
            <label className="sr-only" htmlFor="chat-title-edit">
              Chat title
            </label>
            <input
              id="chat-title-edit"
              value={draft}
              maxLength={255}
              onChange={(event) => setDraft(event.target.value)}
              autoFocus
            />
            <button type="submit" aria-label="Save chat title" disabled={busy || !draft.trim()}>
              <Check size={16} />
            </button>
            <button
              type="button"
              aria-label="Cancel rename"
              onClick={() => {
                setDraft(title);
                setEditing(false);
              }}
              disabled={busy}
            >
              <X size={16} />
            </button>
          </form>
        ) : (
          <h2 className="fb-v2-chat-title">{title}</h2>
        )}
        <p className="fb-v2-chat-subtitle">{subtitle}</p>
        {error ? (
          <p className="fb-v2-chat-error" role="alert">
            {error}
          </p>
        ) : null}
      </div>
      <div className="fb-v2-chat-header-actions">
        <span className="fb-v2-chat-pill">{workspace}</span>
        {onRename ? (
          <button
            type="button"
            className="fb-v2-chat-tool"
            onClick={() => {
              setDraft(title);
              setEditing(true);
            }}
            disabled={busy}
            aria-label="Rename chat"
          >
            <Pencil size={15} /> Rename
          </button>
        ) : null}
        {onDelete ? (
          <button
            type="button"
            className="fb-v2-chat-tool"
            onClick={remove}
            disabled={busy}
            aria-label="Delete chat"
          >
            <Trash2 size={15} /> Delete
          </button>
        ) : null}
      </div>
    </header>
  );
}
