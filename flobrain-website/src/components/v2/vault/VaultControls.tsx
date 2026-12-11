"use client";

import { ChevronDown, CircleAlert, File, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";
import type { VaultFileStatus } from "@/types/vault";
import { STATUS_LABEL, badgeText } from "./vault-format";

export function VaultSection({
  label,
  action,
  children,
}: {
  label: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  const id = `vault-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
  return (
    <section className="fb-v2-vault-section" aria-labelledby={id}>
      <div className="fb-v2-vault-section-head">
        <h3 id={id} className="fb-v2-vault-label">
          {label}
        </h3>
        {action}
      </div>
      {children}
    </section>
  );
}

export function VaultSelect({
  label,
  placeholder,
  value,
  options,
  onChange,
  disabled,
  invalid,
  format,
  id,
}: {
  label: string;
  placeholder: string;
  value: string;
  options: readonly string[];
  onChange: (value: string) => void;
  disabled?: boolean;
  invalid?: boolean;
  format?: (value: string) => string;
  id?: string;
}) {
  return (
    <div className="fb-v2-vault-select" data-active={value ? "" : undefined}>
      <select
        id={id}
        aria-label={label}
        aria-invalid={invalid || undefined}
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        className="fb-v2-vault-field"
        data-empty={value ? undefined : ""}
      >
        <option value="">{placeholder}</option>
        {options.map((option) => (
          <option key={option} value={option}>
            {format ? format(option) : option}
          </option>
        ))}
      </select>
      <ChevronDown size={14} aria-hidden="true" className="fb-v2-vault-select-icon" />
    </div>
  );
}

export function StatusPill({ status }: { status: VaultFileStatus }) {
  return (
    <span className="fb-v2-vault-status" data-status={status}>
      {STATUS_LABEL[status]}
    </span>
  );
}

export function FileBadge({ extension }: { extension: string }) {
  return (
    <span className="fb-v2-vault-badge" aria-hidden="true">
      <File size={14} strokeWidth={1.75} />
      <span>{badgeText(extension)}</span>
    </span>
  );
}

export function VaultErrorState({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="fb-v2-vault-state" data-tone="error" role="alert">
      <span className="fb-v2-vault-state-icon">
        <CircleAlert size={22} aria-hidden="true" />
      </span>
      <p className="fb-v2-vault-state-title">We couldn&apos;t load the vault.</p>
      <p className="fb-v2-vault-state-text">Check your connection and try again.</p>
      <button type="button" className="fb-v2-vault-btn" data-variant="outline" onClick={onRetry}>
        <RefreshCw size={14} aria-hidden="true" />
        Try again
      </button>
    </div>
  );
}
