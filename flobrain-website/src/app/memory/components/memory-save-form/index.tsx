"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, X } from "lucide-react";
import { MEMORY_LIMITS, MEMORY_TYPES, saveMemory, type MemoryType } from "@/lib/api";
import { apiErrorMessage } from "@/lib/api/common";

const TYPE_LABEL: Record<MemoryType, string> = {
  chunk: "Chunk",
  summary: "Summary",
  interaction: "Interaction",
  workflow: "Workflow",
};

/** "Add memory" panel: POST /api/memory/save/, then refreshes the graph. */
export function MemorySaveForm() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [content, setContent] = useState("");
  const [memoryType, setMemoryType] = useState<MemoryType>("chunk");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () => saveMemory({ content, name, memory_type: memoryType }),
    onSuccess: (result) => {
      setName("");
      setContent("");
      setNotice(result.deduplicated ? "Already remembered — merged with an existing memory." : "Memory saved.");
      void queryClient.invalidateQueries({ queryKey: ["memory", "graph"] });
    },
    onError: (err) => setError(apiErrorMessage(err, "Couldn't save the memory.")),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    setNotice(null);
    const text = content.trim();
    if (!text) {
      setError("Write something to remember.");
      return;
    }
    if (text.length > MEMORY_LIMITS.content) {
      setError(`At most ${MEMORY_LIMITS.content} characters.`);
      return;
    }
    setError(null);
    save.mutate();
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => {
          setOpen(true);
          setNotice(null);
        }}
        className="fb-memory-surface flex items-center justify-center gap-2 rounded-xl border px-3 py-2.5 text-sm font-medium text-[var(--fb-memory-heading)] transition-colors hover:bg-[var(--fb-memory-nav-hover)] sm:rounded-2xl"
      >
        <Plus className="h-4 w-4" aria-hidden="true" />
        Add memory
      </button>
    );
  }

  const inputClass =
    "fb-memory-input w-full rounded-lg border px-3 py-2 text-sm text-[var(--fb-memory-text)] placeholder:text-[var(--fb-memory-text-subtle)] focus:outline-none";

  return (
    <form
      onSubmit={submit}
      aria-label="Add memory"
      className="fb-memory-surface space-y-3 rounded-xl border p-3 sm:rounded-2xl sm:p-4"
    >
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-[var(--fb-memory-heading)]">Add memory</h2>
        <button
          type="button"
          aria-label="Close add memory"
          onClick={() => setOpen(false)}
          className="rounded-md p-1 text-[var(--fb-memory-text-muted)] hover:bg-[var(--fb-memory-nav-hover)]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      <input
        aria-label="Memory title (optional)"
        placeholder="Title (optional)"
        maxLength={MEMORY_LIMITS.name}
        value={name}
        onChange={(event) => setName(event.target.value)}
        className={inputClass}
      />
      <textarea
        aria-label="Memory content"
        placeholder="What should FloBrain remember?"
        rows={4}
        maxLength={MEMORY_LIMITS.content}
        value={content}
        onChange={(event) => {
          setContent(event.target.value);
          setError(null);
        }}
        className={`${inputClass} resize-y`}
      />
      <div className="flex items-center justify-between gap-2 text-xs text-[var(--fb-memory-text-muted)]">
        <select
          aria-label="Memory type"
          value={memoryType}
          onChange={(event) => setMemoryType(event.target.value as MemoryType)}
          className={`${inputClass} w-auto`}
        >
          {MEMORY_TYPES.map((type) => (
            <option key={type} value={type}>
              {TYPE_LABEL[type]}
            </option>
          ))}
        </select>
        <span>
          {content.length}/{MEMORY_LIMITS.content}
        </span>
      </div>
      {error ? (
        <p role="alert" className="text-xs text-[var(--fb-memory-error)]">
          {error}
        </p>
      ) : null}
      {notice ? (
        <p role="status" className="text-xs text-[var(--fb-memory-success)]">
          {notice}
        </p>
      ) : null}
      <button
        type="submit"
        disabled={save.isPending}
        className="w-full rounded-lg bg-[var(--fb-memory-btn)] px-3 py-2 text-sm font-medium text-[var(--fb-memory-btn-text)] transition-colors hover:bg-[var(--fb-memory-btn-hover)] disabled:opacity-60"
      >
        {save.isPending ? "Saving…" : "Save memory"}
      </button>
    </form>
  );
}
