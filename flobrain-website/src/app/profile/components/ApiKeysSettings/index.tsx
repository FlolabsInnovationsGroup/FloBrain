"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Pencil, ShieldCheck, Trash2 } from "lucide-react";
import { cn } from "@/lib/utils";
import {
  KEY_LIMITS,
  KEY_PROVIDERS,
  createKey,
  deleteKey,
  fetchKeys,
  keysKeys,
  renameKey,
  validateKey,
  validateKeyInput,
  validateKeyLabel,
  type KeyProvider,
  type ProviderKeyApi,
} from "@/lib/api/keys";
import { formatIsoDate } from "@/lib/v2-api";
import {
  settingsBtnPrimary,
  settingsBtnSecondary,
  settingsCardClass,
  settingsInputClass,
  settingsTextLabel,
  settingsTextMuted,
} from "../settings-styles";
import { ConfirmButton, SettingsError, SettingsNotice } from "../ConfirmButton";
import { apiErrorMessage, apiFieldErrors } from "@/lib/api/common";

const STATE_LABEL: Record<string, string> = {
  active: "Active",
  pending: "Not validated",
  disabled: "Disabled",
  expired: "Expired",
};

/** Personal provider keys. The key value is write-only and never shown. */
export default function ApiKeysSettings() {
  const queryClient = useQueryClient();
  const keys = useQuery({ queryKey: keysKeys.all, queryFn: fetchKeys });
  const [provider, setProvider] = useState<KeyProvider>("openai");
  const [label, setLabel] = useState("");
  const [secret, setSecret] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  // No mutation variables: the secret is read from state at call time so it
  // never lands in the TanStack mutation cache.
  const add = useMutation({
    mutationFn: () => createKey({ provider, label, api_key: secret }),
    onSuccess: () => {
      setLabel("");
      setMessage("Key saved. Validate it to start using it.");
      void queryClient.invalidateQueries({ queryKey: keysKeys.all });
    },
    onError: (error) => {
      const fields = apiFieldErrors(error);
      setFormError(fields.api_key ?? fields.provider ?? fields.label ?? apiErrorMessage(error, "Couldn't save the key."));
    },
    // Never keep the secret around, whatever the outcome.
    onSettled: () => setSecret(""),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    setMessage(null);
    const payload = { provider, label, api_key: secret };
    const problem = validateKeyInput(payload);
    if (problem) {
      setFormError(problem);
      return;
    }
    setFormError(null);
    add.mutate();
  }

  return (
    <div className="space-y-6">
      <p className={settingsTextMuted}>
        Use your own provider key for AI requests. Keys are encrypted on the server and can&apos;t be viewed again.
      </p>

      <form onSubmit={submit} className={cn(settingsCardClass, "space-y-3")} aria-label="Add API key">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block">
            <span className={cn(settingsTextLabel, "mb-1 block")}>Provider</span>
            <select
              value={provider}
              onChange={(event) => setProvider(event.target.value as KeyProvider)}
              className={settingsInputClass}
            >
              {KEY_PROVIDERS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className={cn(settingsTextLabel, "mb-1 block")}>Label (optional)</span>
            <input
              value={label}
              maxLength={KEY_LIMITS.label}
              onChange={(event) => setLabel(event.target.value)}
              placeholder="Personal key"
              className={settingsInputClass}
            />
          </label>
        </div>
        <label className="block">
          <span className={cn(settingsTextLabel, "mb-1 block")}>API key</span>
          <input
            type="password"
            name="api-key"
            autoComplete="off"
            spellCheck={false}
            value={secret}
            maxLength={KEY_LIMITS.keyMax}
            onChange={(event) => {
              setSecret(event.target.value);
              setFormError(null);
            }}
            placeholder="sk-…"
            className={settingsInputClass}
          />
        </label>
        {formError ? <SettingsError>{formError}</SettingsError> : null}
        {message ? <SettingsNotice>{message}</SettingsNotice> : null}
        <button type="submit" className={settingsBtnPrimary} disabled={add.isPending}>
          {add.isPending ? "Saving…" : "Save key"}
        </button>
      </form>

      <section aria-label="Your API keys" className="space-y-2">
        <h3 className={settingsTextLabel}>Your keys</h3>
        {keys.isPending ? (
          <p className={settingsTextMuted}>Loading keys…</p>
        ) : keys.isError ? (
          <div className="space-y-2">
            <SettingsError>{apiErrorMessage(keys.error, "Couldn't load your keys.")}</SettingsError>
            <button type="button" className={settingsBtnSecondary} onClick={() => void keys.refetch()}>
              Retry
            </button>
          </div>
        ) : keys.data.length === 0 ? (
          <p className={settingsTextMuted}>You haven&apos;t added any keys.</p>
        ) : (
          <ul className="space-y-2">
            {keys.data.map((key) => (
              <KeyRow key={key.id} item={key} />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function KeyRow({ item }: { item: ProviderKeyApi }) {
  const queryClient = useQueryClient();
  const [result, setResult] = useState<string | null>(null);
  const providerLabel = KEY_PROVIDERS.find((p) => p.value === item.provider)?.label ?? item.provider;
  const name = item.label || `${providerLabel} key`;

  const check = useMutation({
    mutationFn: () => validateKey(item.id),
    onSuccess: (data) => {
      setResult(
        data.status === "valid"
          ? "The key works."
          : data.status === "rejected"
            ? "The provider rejected this key."
            : "The provider couldn't confirm this key. Try again later."
      );
      void queryClient.invalidateQueries({ queryKey: keysKeys.all });
    },
    onError: () => setResult(null),
  });

  const remove = useMutation({
    mutationFn: () => deleteKey(item.id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: keysKeys.all }),
  });

  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(item.label);
  const [renameError, setRenameError] = useState<string | null>(null);

  const rename = useMutation({
    mutationFn: (label: string) => renameKey(item.id, label),
    onSuccess: (updated) => {
      queryClient.setQueryData<ProviderKeyApi[]>(keysKeys.all, (rows) =>
        rows?.map((row) => (row.id === updated.id ? { ...row, ...updated } : row))
      );
      setEditing(false);
      setRenameError(null);
      void queryClient.invalidateQueries({ queryKey: keysKeys.all });
    },
    onError: (error) => {
      setRenameError(apiFieldErrors(error).label ?? apiErrorMessage(error, "Couldn't rename the key."));
    },
  });

  function startEditing() {
    setDraft(item.label);
    setRenameError(null);
    setEditing(true);
  }

  function submitRename(event: FormEvent) {
    event.preventDefault();
    const problem = validateKeyLabel(draft);
    if (problem) {
      setRenameError(problem);
      return;
    }
    if (draft.trim() === item.label) {
      setEditing(false);
      return;
    }
    rename.mutate(draft);
  }

  return (
    <li className={cn(settingsCardClass, "space-y-2")}>
      <div className="flex flex-wrap items-center gap-3">
        <KeyRound className="h-4 w-4 text-[var(--fb-brain-text-muted)]" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          {editing ? (
            <form onSubmit={submitRename} className="flex flex-wrap items-center gap-2" aria-label={`Rename ${name}`}>
              <input
                value={draft}
                autoFocus
                maxLength={KEY_LIMITS.label}
                aria-label="Key label"
                placeholder={`${providerLabel} key`}
                onChange={(event) => {
                  setDraft(event.target.value);
                  setRenameError(null);
                }}
                onKeyDown={(event) => {
                  if (event.key === "Escape") setEditing(false);
                }}
                className={cn(settingsInputClass, "min-w-0 flex-1 px-3 py-1.5")}
              />
              <button
                type="submit"
                className={cn("px-3 py-1.5 text-xs", settingsBtnPrimary)}
                disabled={rename.isPending}
              >
                {rename.isPending ? "Saving…" : "Save"}
              </button>
              <button
                type="button"
                className={cn("px-3 py-1.5 text-xs", settingsBtnSecondary)}
                disabled={rename.isPending}
                onClick={() => setEditing(false)}
              >
                Cancel
              </button>
            </form>
          ) : (
            <p className="truncate font-medium text-[var(--fb-brain-heading)]">{name}</p>
          )}
          <p className={settingsTextMuted}>
            {providerLabel} · {STATE_LABEL[item.state ?? ""] ?? item.state} · added {formatIsoDate(item.created_at.slice(0, 10))}
          </p>
        </div>
        {editing ? null : (
          <button
            type="button"
            aria-label={`Rename ${name}`}
            className={cn("flex items-center gap-1.5 px-3 py-1.5 text-xs", settingsBtnSecondary)}
            onClick={startEditing}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            Rename
          </button>
        )}
        <button
          type="button"
          className={cn("flex items-center gap-1.5 px-3 py-1.5 text-xs", settingsBtnSecondary)}
          disabled={check.isPending}
          onClick={() => check.mutate()}
        >
          <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
          {check.isPending ? "Checking…" : "Validate"}
        </button>
        <ConfirmButton
          label="Delete"
          ariaLabel={`Delete ${name}`}
          icon={<Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
          question="Delete this key?"
          busy={remove.isPending}
          onConfirm={() => remove.mutate()}
        />
      </div>
      {renameError ? <SettingsError>{renameError}</SettingsError> : null}
      {result ? <SettingsNotice>{result}</SettingsNotice> : null}
      {check.isError ? <SettingsError>{apiErrorMessage(check.error, "Validation failed.")}</SettingsError> : null}
      {remove.isError ? <SettingsError>{apiErrorMessage(remove.error, "Couldn't delete the key.")}</SettingsError> : null}
    </li>
  );
}
