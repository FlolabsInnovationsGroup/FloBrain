"use client";

import { useCallback, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Bold,
  Italic,
  Underline,
  List,
  ListOrdered,
  AlignLeft,
  AlignCenter,
  AlignRight,
  Undo2,
  Redo2,
  Save,
  Trash2,
} from "lucide-react";
import { v2Keys } from "@/lib/v2-api";
import {
  DEFAULT_DOC_TITLE,
  DOC_TITLE_MAX,
  createDocument,
  deleteDocument,
  docKeys,
  fetchDocument,
  sanitizeDocHtml,
  updateDocument,
} from "@/lib/api/docs";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";

/** Creates a document, or edits one when `docId` is given. */
export function NewDocEditor({ docId }: { docId?: number }) {
  const editorRef = useRef<HTMLDivElement | null>(null);
  const filledRef = useRef(false);
  const router = useRouter();
  const queryClient = useQueryClient();
  const isEdit = docId !== undefined;
  const [title, setTitle] = useState<string | null>(null);
  const [isDirty, setIsDirty] = useState(false);
  const [saveStatus, setSaveStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [errorText, setErrorText] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const doc = useQuery({
    queryKey: docKeys.detail(docId ?? 0),
    queryFn: () => fetchDocument(docId as number),
    enabled: isEdit,
  });
  const titleValue = title ?? doc.data?.title ?? DEFAULT_DOC_TITLE;

  // Fill the editor once with the stored HTML, rebuilt from an allow-list.
  const setEditor = useCallback(
    (node: HTMLDivElement | null) => {
      editorRef.current = node;
      if (node && doc.data && !filledRef.current) {
        node.replaceChildren(sanitizeDocHtml(doc.data.content));
        filledRef.current = true;
      }
    },
    [doc.data]
  );

  function invalidateLists() {
    void queryClient.invalidateQueries({ queryKey: v2Keys.docs });
    void queryClient.invalidateQueries({ queryKey: v2Keys.docsRecent });
  }

  const saveMutation = useMutation({
    mutationFn: (body: { title: string; content: string }) =>
      isEdit ? updateDocument(docId, body) : createDocument(body),
    onMutate: () => {
      setSaveStatus("saving");
      setErrorText(null);
    },
    onSuccess: (saved) => {
      setSaveStatus("saved");
      setIsDirty(false);
      invalidateLists();
      queryClient.setQueryData(docKeys.detail(saved.id), saved);
      if (!isEdit) router.replace(`/docs/${saved.id}`);
    },
    onError: (error) => {
      setSaveStatus("error");
      setErrorText(apiErrorMessage(error, "Save failed — try again"));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => deleteDocument(docId as number),
    onSuccess: () => {
      invalidateLists();
      queryClient.removeQueries({ queryKey: docKeys.detail(docId as number) });
      router.replace("/docs/library");
    },
    onError: (error) => {
      setConfirmDelete(false);
      setErrorText(apiErrorMessage(error, "Couldn't delete the document."));
    },
  });

  function applyFormat(command: string, value?: string) {
    editorRef.current?.focus();
    document.execCommand(command, false, value);
    setIsDirty(true);
    setSaveStatus("idle");
  }

  function applyBlockFormat(tag: "H1" | "H2" | "P") {
    applyFormat("formatBlock", tag);
  }

  function handleContentChange() {
    setIsDirty(true);
    setSaveStatus("idle");
  }

  function saveDocument() {
    const content = editorRef.current?.innerHTML ?? "";
    saveMutation.mutate({ title: titleValue.trim() || DEFAULT_DOC_TITLE, content });
  }

  if (isEdit && (doc.isPending || doc.isError)) {
    const notFound = doc.isError && apiErrorStatus(doc.error) === 404;
    return (
      <div className="flex min-h-full flex-col gap-4 p-5 sm:p-6" style={{ color: "var(--fb-v2-text)" }}>
        <Link href="/docs/library" className="flex items-center gap-2 text-sm" style={{ color: "var(--fb-v2-text-muted)" }}>
          <ArrowLeft size={17} />
          Back to Library
        </Link>
        {doc.isPending ? (
          <p className="text-sm" style={{ color: "var(--fb-v2-text-muted)" }} aria-busy="true">
            Loading document…
          </p>
        ) : (
          <div role="alert" className="text-sm" style={{ color: "var(--fb-v2-error)" }}>
            {notFound ? "This document doesn't exist or was deleted." : apiErrorMessage(doc.error, "Couldn't load the document.")}
            {!notFound ? (
              <button type="button" className="ml-3 underline" onClick={() => void doc.refetch()}>
                Try again
              </button>
            ) : null}
          </div>
        )}
      </div>
    );
  }

  const statusLabel =
    saveStatus === "saving"
      ? "Saving…"
      : saveStatus === "saved"
        ? "Saved"
        : saveStatus === "error"
          ? (errorText ?? "Save failed — try again")
          : isDirty
            ? "Unsaved changes"
            : "No changes";

  const toolbarButton =
    "flex h-8 min-w-8 cursor-pointer items-center justify-center rounded-md px-2 text-sm transition-colors hover:bg-white/10 active:scale-95";

  return (
    <div
      className="flex min-h-full flex-col gap-5 p-5 sm:p-6"
      style={{ color: "var(--fb-v2-text)" }}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href={isEdit ? "/docs/library" : "/docs"}
          className="flex items-center gap-2 text-sm transition-colors hover:text-blue-400"
          style={{ color: "var(--fb-v2-text-muted)" }}
        >
          <ArrowLeft size={17} />
          {isEdit ? "Back to Library" : "Back to My Docs"}
        </Link>

        <div className="flex items-center gap-2">
          {isEdit ? (
            confirmDelete ? (
              <span className="flex items-center gap-2 text-xs" role="group" aria-label="Confirm delete">
                <span style={{ color: "var(--fb-v2-text-muted)" }}>Delete this document?</span>
                <button
                  type="button"
                  onClick={() => setConfirmDelete(false)}
                  className="cursor-pointer rounded-md border px-3 py-2 text-xs"
                  style={{ borderColor: "var(--fb-v2-border)" }}
                  disabled={deleteMutation.isPending}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={() => deleteMutation.mutate()}
                  disabled={deleteMutation.isPending}
                  className="cursor-pointer rounded-md px-3 py-2 text-xs font-semibold disabled:opacity-60"
                  style={{ background: "var(--fb-v2-error)", color: "var(--fb-v2-on-accent)" }}
                >
                  {deleteMutation.isPending ? "Deleting…" : "Delete"}
                </button>
              </span>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmDelete(true)}
                className="flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-xs font-semibold"
                style={{ borderColor: "var(--fb-v2-error)", color: "var(--fb-v2-error)" }}
              >
                <Trash2 size={15} />
                Delete
              </button>
            )
          ) : null}

        <button
          type="button"
          onClick={saveDocument}
          disabled={saveMutation.isPending}
          className="flex cursor-pointer items-center gap-2 rounded-md bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-blue-700 disabled:opacity-60"
        >
          <Save size={15} />
          {saveMutation.isPending ? "Saving…" : "Save"}
        </button>
        </div>
      </div>

      <div>
        <input
          value={titleValue}
          maxLength={DOC_TITLE_MAX}
          onChange={(event) => {
            setTitle(event.target.value);
            setIsDirty(true);
            setSaveStatus("idle");
          }}
          placeholder="Document title"
          aria-label="Document title"
          className="w-full border-b bg-transparent pb-3 text-2xl font-semibold outline-none transition-colors focus:border-blue-500"
          style={{ color: "var(--fb-v2-heading)", borderColor: "var(--fb-v2-border)" }}
        />
      </div>

      <div
        className="flex flex-wrap items-center gap-1 rounded-lg border p-2"
        style={{ background: "var(--fb-v2-surface)", borderColor: "var(--fb-v2-border)" }}
      >
        <select
          aria-label="Text style"
          defaultValue="P"
          onChange={(event) => applyBlockFormat(event.target.value as "H1" | "H2" | "P")}
          className="h-8 cursor-pointer rounded-md border bg-transparent px-2 text-xs outline-none"
          style={{ borderColor: "var(--fb-v2-border)", color: "var(--fb-v2-text)" }}
        >
          <option value="P" className="bg-neutral-800">Body</option>
          <option value="H1" className="bg-neutral-800">Heading 1</option>
          <option value="H2" className="bg-neutral-800">Heading 2</option>
        </select>

        <div className="mx-1 h-6 w-px" style={{ background: "var(--fb-v2-border)" }} />

        <button type="button" className={toolbarButton} title="Bold" aria-label="Bold" onClick={() => applyFormat("bold")}>
          <Bold size={16} />
        </button>
        <button type="button" className={toolbarButton} title="Italic" aria-label="Italic" onClick={() => applyFormat("italic")}>
          <Italic size={16} />
        </button>
        <button type="button" className={toolbarButton} title="Underline" aria-label="Underline" onClick={() => applyFormat("underline")}>
          <Underline size={16} />
        </button>

        <div className="mx-1 h-6 w-px" style={{ background: "var(--fb-v2-border)" }} />

        <button type="button" className={toolbarButton} title="Bullet list" aria-label="Bullet list" onClick={() => applyFormat("insertUnorderedList")}>
          <List size={17} />
        </button>
        <button type="button" className={toolbarButton} title="Numbered list" aria-label="Numbered list" onClick={() => applyFormat("insertOrderedList")}>
          <ListOrdered size={17} />
        </button>

        <div className="mx-1 h-6 w-px" style={{ background: "var(--fb-v2-border)" }} />

        <button type="button" className={toolbarButton} title="Align left" aria-label="Align left" onClick={() => applyFormat("justifyLeft")}>
          <AlignLeft size={16} />
        </button>
        <button type="button" className={toolbarButton} title="Align center" aria-label="Align center" onClick={() => applyFormat("justifyCenter")}>
          <AlignCenter size={16} />
        </button>
        <button type="button" className={toolbarButton} title="Align right" aria-label="Align right" onClick={() => applyFormat("justifyRight")}>
          <AlignRight size={16} />
        </button>

        <div className="mx-1 h-6 w-px" style={{ background: "var(--fb-v2-border)" }} />

        <button type="button" className={toolbarButton} title="Undo" aria-label="Undo" onClick={() => applyFormat("undo")}>
          <Undo2 size={16} />
        </button>
        <button type="button" className={toolbarButton} title="Redo" aria-label="Redo" onClick={() => applyFormat("redo")}>
          <Redo2 size={16} />
        </button>
      </div>

      <div
        className="min-h-[500px] flex-1 rounded-lg border p-6 sm:p-8"
        style={{ background: "var(--fb-v2-surface)", borderColor: "var(--fb-v2-border)" }}
      >
        <div
          ref={setEditor}
          contentEditable
          suppressContentEditableWarning
          onInput={handleContentChange}
          role="textbox"
          aria-label="Document writing area"
          aria-multiline="true"
          data-placeholder="Start writing your document here..."
          className="min-h-[450px] w-full text-sm leading-7 outline-none [&_h1]:my-3 [&_h1]:text-2xl [&_h1]:font-bold [&_h2]:my-2 [&_h2]:text-xl [&_h2]:font-semibold [&_ul]:list-disc [&_ul]:pl-6 [&_ol]:list-decimal [&_ol]:pl-6"
          style={{ color: "var(--fb-v2-text)" }}
        />
      </div>

      <div className="flex items-center justify-between text-xs">
        <span
          style={{
            color:
              saveStatus === "error"
                ? "var(--fb-v2-error)"
                : saveStatus === "saved"
                  ? "var(--fb-v2-success)"
                  : "var(--fb-v2-text-muted)",
          }}
        >
          {statusLabel}
        </span>
        <span style={{ color: "var(--fb-v2-text-subtle)" }}>
          {errorText && saveStatus !== "error" ? errorText : "Your document"}
        </span>
      </div>
    </div>
  );
}
