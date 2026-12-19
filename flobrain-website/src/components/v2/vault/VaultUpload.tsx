"use client";

import { ArrowUp, ChevronDown, File, Plus, X } from "lucide-react";
import { useId, useRef, useState, type DragEvent, type KeyboardEvent } from "react";
import type { VaultFilterOptions, VaultUploadDraft } from "@/types/vault";
import { VAULT_EXTENSIONS, VAULT_LIMITS } from "@/lib/vault-api";
import { VaultSelect } from "./VaultControls";

export const EMPTY_DRAFT: VaultUploadDraft = {
  file: null,
  fileName: "",
  originalFileName: "",
  sizeBytes: null,
  project: "",
  team: "",
  version: "",
  wip: false,
  tags: [],
  keywords: [],
  description: "",
};

/** Fields the vault needs before a file can be sent for approval. */
export function missingUploadFields(draft: VaultUploadDraft): string[] {
  const missing: string[] = [];
  if (!draft.originalFileName) missing.push("file");
  if (!draft.fileName.trim()) missing.push("fileName");
  if (!draft.project) missing.push("project");
  if (!draft.team) missing.push("team");
  if (!draft.version) missing.push("version");
  return missing;
}

export function UploadBar({ onOpen }: { onOpen: () => void }) {
  return (
    <button type="button" className="fb-v2-vault-upload-bar" onClick={onOpen}>
      <span className="fb-v2-vault-plus" aria-hidden="true">
        <Plus size={18} />
      </span>
      <span className="fb-v2-vault-upload-text">
        <span className="fb-v2-vault-upload-title">Start a new upload</span>
        <span className="fb-v2-vault-upload-hint">Press + to add a file &amp; its details</span>
      </span>
      <ChevronDown size={16} aria-hidden="true" className="fb-v2-vault-upload-chevron" />
    </button>
  );
}

function ChipInput({
  label,
  placeholder,
  values,
  onChange,
}: {
  label: string;
  placeholder: string;
  values: string[];
  onChange: (values: string[]) => void;
}) {
  const [text, setText] = useState("");
  const inputId = useId();

  function add() {
    const value = text.trim().replace(/,$/, "").trim();
    if (value && !values.includes(value) && values.length < VAULT_LIMITS.maxTags) onChange([...values, value]);
    setText("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      add();
    } else if (event.key === "Backspace" && !text && values.length > 0) {
      onChange(values.slice(0, -1));
    }
  }

  return (
    <div className="fb-v2-vault-chipfield-wrap">
      <label htmlFor={inputId} className="fb-v2-vault-field-label">
        {label}
      </label>
      <div className="fb-v2-vault-chipfield">
        <ul className="fb-v2-vault-chips">
          {values.map((value) => (
            <li key={value} className="fb-v2-vault-chip">
              {value}
              <button
                type="button"
                aria-label={`Remove ${value}`}
                onClick={() => onChange(values.filter((item) => item !== value))}
              >
                <X size={11} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
        <input
          id={inputId}
          value={text}
          placeholder={placeholder}
          maxLength={VAULT_LIMITS.tag}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKeyDown}
          onBlur={add}
        />
      </div>
    </div>
  );
}

function withoutExtension(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot > 0 ? name.slice(0, dot) : name;
}

export function UploadForm({
  draft,
  options,
  submitting,
  onChange,
  onCancel,
  onSubmit,
}: {
  draft: VaultUploadDraft;
  options: VaultFilterOptions | undefined;
  submitting: boolean;
  onChange: (draft: VaultUploadDraft) => void;
  onCancel: () => void;
  onSubmit: () => void;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [triedSubmit, setTriedSubmit] = useState(false);
  const missing = missingUploadFields(draft);
  const ids = {
    name: useId(),
    project: useId(),
    team: useId(),
    version: useId(),
    wip: useId(),
    desc: useId(),
    hint: useId(),
  };
  const invalid = (field: string) => triedSubmit && missing.includes(field);

  function pickFile(file: globalThis.File | undefined) {
    if (!file) return;
    onChange({
      ...draft,
      file,
      originalFileName: file.name,
      sizeBytes: file.size,
      fileName: draft.fileName || withoutExtension(file.name),
    });
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    pickFile(event.dataTransfer.files[0]);
  }

  function submit() {
    setTriedSubmit(true);
    if (missing.length === 0) onSubmit();
  }

  return (
    <form
      className="fb-v2-vault-upload-form"
      aria-label="New upload"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <div
        className="fb-v2-vault-drop"
        data-dragging={dragging ? "" : undefined}
        data-invalid={invalid("file") ? "" : undefined}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <button
          type="button"
          className="fb-v2-vault-drop-button"
          aria-label={
            draft.originalFileName ? "Choose a different file" : "Choose a file to upload"
          }
          onClick={() => fileInput.current?.click()}
        >
          <ArrowUp size={16} aria-hidden="true" />
        </button>
        {draft.originalFileName ? (
          <span className="fb-v2-vault-drop-file">
            <File size={14} aria-hidden="true" />
            {draft.originalFileName}
          </span>
        ) : (
          <span className="fb-v2-vault-drop-hint">
            Drop a file here, or press the arrow to browse
          </span>
        )}
        <input
          ref={fileInput}
          type="file"
          accept={VAULT_EXTENSIONS.map((ext) => `.${ext}`).join(",")}
          className="sr-only"
          tabIndex={-1}
          aria-hidden="true"
          onChange={(event) => pickFile(event.target.files?.[0])}
        />
      </div>

      <div className="fb-v2-vault-upload-grid">
        <input
          id={ids.name}
          className="fb-v2-vault-field"
          aria-label="File name"
          placeholder="File name"
          maxLength={VAULT_LIMITS.fileName}
          value={draft.fileName}
          aria-invalid={invalid("fileName") || undefined}
          aria-describedby={ids.hint}
          data-active={draft.fileName ? "" : undefined}
          onChange={(event) => onChange({ ...draft, fileName: event.target.value })}
        />
        <VaultSelect
          id={ids.project}
          label="Project"
          placeholder="Project"
          value={draft.project}
          options={options?.projects ?? []}
          invalid={invalid("project")}
          onChange={(project) => onChange({ ...draft, project })}
        />
        <VaultSelect
          id={ids.team}
          label="Team"
          placeholder="Team"
          value={draft.team}
          options={options?.teams ?? []}
          invalid={invalid("team")}
          onChange={(team) => onChange({ ...draft, team })}
        />
        <VaultSelect
          id={ids.version}
          label="Version"
          placeholder="Version"
          value={draft.version}
          options={options?.versions ?? []}
          invalid={invalid("version")}
          onChange={(version) => onChange({ ...draft, version })}
        />
        <label
          className="fb-v2-vault-field fb-v2-vault-wip"
          htmlFor={ids.wip}
          data-active={draft.wip ? "" : undefined}
        >
          <input
            id={ids.wip}
            type="checkbox"
            className="fb-v2-vault-check"
            checked={draft.wip}
            onChange={(event) => onChange({ ...draft, wip: event.target.checked })}
          />
          WIP
        </label>
      </div>

      <div className="fb-v2-vault-upload-pair">
        <ChipInput
          label="Tags"
          placeholder="Add a tag..."
          values={draft.tags}
          onChange={(tags) => onChange({ ...draft, tags })}
        />
        <ChipInput
          label="Keywords — searchable"
          placeholder="Add a keyword..."
          values={draft.keywords}
          onChange={(keywords) => onChange({ ...draft, keywords })}
        />
      </div>

      <div>
        <label htmlFor={ids.desc} className="fb-v2-vault-field-label">
          Description
        </label>
        <textarea
          id={ids.desc}
          className="fb-v2-vault-field fb-v2-vault-textarea"
          placeholder="What is this file and why does it matter?"
          maxLength={VAULT_LIMITS.description}
          value={draft.description}
          onChange={(event) => onChange({ ...draft, description: event.target.value })}
        />
      </div>

      <div className="fb-v2-vault-upload-foot">
        <p id={ids.hint} className="fb-v2-vault-upload-hint-text" aria-live="polite">
          {missing.length > 0 ? "Add a file name, project, team and version to save." : ""}
        </p>
        <button type="button" className="fb-v2-vault-btn" data-variant="outline" onClick={onCancel}>
          Cancel
        </button>
        <button
          type="submit"
          className="fb-v2-vault-btn"
          data-variant="primary"
          disabled={submitting}
        >
          {submitting ? "Checking…" : "Request Approval"}
        </button>
      </div>
    </form>
  );
}
