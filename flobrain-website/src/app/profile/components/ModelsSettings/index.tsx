"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { cn } from "@/lib/utils";
import {
  INPUT_TYPES,
  MODEL_LIMITS,
  PROVIDER_TYPES,
  createModel,
  deleteModel,
  fetchModels,
  modelKeys,
  parseCapabilities,
  updateModel,
  validateModel,
  type AIModelApi,
  type ModelInputType,
  type ProviderType,
} from "@/lib/api/models";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import {
  settingsBtnPrimary,
  settingsBtnSecondary,
  settingsCardClass,
  settingsInputClass,
  settingsTextLabel,
  settingsTextMuted,
} from "../settings-styles";
import { ConfirmButton, SettingsError } from "../ConfirmButton";

type FormState = {
  name: string;
  provider_name: string;
  provider_type: ProviderType;
  supported_input_types: ModelInputType[];
  capabilities: string;
};

const EMPTY_FORM: FormState = {
  name: "",
  provider_name: "",
  provider_type: "private",
  supported_input_types: ["text"],
  capabilities: "",
};

function toForm(model: AIModelApi): FormState {
  return {
    name: model.name,
    provider_name: model.provider_name,
    provider_type: model.provider_type,
    supported_input_types: model.supported_input_types,
    capabilities: model.capabilities.join(", "),
  };
}

/**
 * Shared model registry. Everyone can read it; admin controls only show when
 * `canManage` is true and are hidden as soon as a write returns 403.
 */
export default function ModelsSettings({ canManage = false }: { canManage?: boolean }) {
  const queryClient = useQueryClient();
  const models = useQuery({ queryKey: modelKeys.all, queryFn: fetchModels });
  const [forbidden, setForbidden] = useState(false);
  const [editing, setEditing] = useState<AIModelApi | "new" | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const admin = canManage && !forbidden;

  function handleWriteError(error: unknown, fallback: string) {
    if (apiErrorStatus(error) === 403) {
      setForbidden(true);
      setEditing(null);
      setActionError("Only workspace admins can change the model registry.");
      return;
    }
    setActionError(apiErrorMessage(error, fallback));
  }

  const remove = useMutation({
    mutationFn: (id: number) => deleteModel(id),
    onMutate: () => setActionError(null),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: modelKeys.all }),
    onError: (error) => handleWriteError(error, "Couldn't delete the model."),
  });

  if (models.isPending) return <p className={settingsTextMuted}>Loading models…</p>;
  if (models.isError) {
    return (
      <div className="space-y-2">
        <SettingsError>{apiErrorMessage(models.error, "Couldn't load the model registry.")}</SettingsError>
        <button type="button" className={settingsBtnSecondary} onClick={() => void models.refetch()}>
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <p className={settingsTextMuted}>Models available to FloBrain.</p>
        {admin && editing === null ? (
          <button
            type="button"
            className={cn("flex items-center gap-2", settingsBtnPrimary)}
            onClick={() => {
              setActionError(null);
              setEditing("new");
            }}
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add model
          </button>
        ) : null}
      </div>

      {actionError ? <SettingsError>{actionError}</SettingsError> : null}

      {admin && editing === "new" ? (
        <ModelForm
          initial={EMPTY_FORM}
          onCancel={() => setEditing(null)}
          onDone={() => setEditing(null)}
          onForbidden={(error) => handleWriteError(error, "")}
        />
      ) : null}

      {models.data.length === 0 ? (
        <p className={settingsTextMuted}>No models are registered yet.</p>
      ) : (
        <ul className="space-y-2">
          {models.data.map((model) =>
            admin && editing !== null && editing !== "new" && editing.id === model.id ? (
              <li key={model.id}>
                <ModelForm
                  modelId={model.id}
                  initial={toForm(model)}
                  onCancel={() => setEditing(null)}
                  onDone={() => setEditing(null)}
                  onForbidden={(error) => handleWriteError(error, "")}
                />
              </li>
            ) : (
              <li key={model.id} className={cn(settingsCardClass, "flex flex-wrap items-start gap-3")}>
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-[var(--fb-brain-heading)]">{model.name}</p>
                  <p className={settingsTextMuted}>
                    {model.provider_name} · {PROVIDER_TYPES.find((t) => t.value === model.provider_type)?.label ?? model.provider_type}
                  </p>
                  <p className={settingsTextMuted}>
                    Inputs: {model.supported_input_types.join(", ")} · Capabilities: {model.capabilities.join(", ")}
                  </p>
                </div>
                {admin ? (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      aria-label={`Edit ${model.name}`}
                      className={cn("flex items-center gap-1.5 px-3 py-1.5 text-xs", settingsBtnSecondary)}
                      onClick={() => {
                        setActionError(null);
                        setEditing(model);
                      }}
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                      Edit
                    </button>
                    <ConfirmButton
                      label="Delete"
                      ariaLabel={`Delete ${model.name}`}
                      icon={<Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
                      question={`Delete ${model.name}?`}
                      busy={remove.isPending}
                      onConfirm={() => remove.mutate(model.id)}
                    />
                  </div>
                ) : null}
              </li>
            )
          )}
        </ul>
      )}
    </div>
  );
}

function ModelForm({
  modelId,
  initial,
  onCancel,
  onDone,
  onForbidden,
}: {
  modelId?: number;
  initial: FormState;
  onCancel: () => void;
  onDone: () => void;
  onForbidden: (error: unknown) => void;
}) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState<FormState>(initial);
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () => {
      const body = {
        name: form.name.trim(),
        provider_name: form.provider_name.trim(),
        provider_type: form.provider_type,
        supported_input_types: form.supported_input_types,
        capabilities: parseCapabilities(form.capabilities),
      };
      return modelId === undefined ? createModel(body) : updateModel(modelId, body);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: modelKeys.all });
      onDone();
    },
    onError: (err) => {
      if (apiErrorStatus(err) === 403) onForbidden(err);
      else setError(apiErrorMessage(err, "Couldn't save the model."));
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const problem = validateModel({
      name: form.name,
      provider_name: form.provider_name,
      provider_type: form.provider_type,
      supported_input_types: form.supported_input_types,
      capabilities: parseCapabilities(form.capabilities),
    });
    setError(problem);
    if (!problem) save.mutate();
  }

  function toggleInput(value: ModelInputType) {
    setForm((current) => ({
      ...current,
      supported_input_types: current.supported_input_types.includes(value)
        ? current.supported_input_types.filter((item) => item !== value)
        : [...current.supported_input_types, value],
    }));
  }

  return (
    <form onSubmit={submit} className={cn(settingsCardClass, "space-y-3")} aria-label={modelId === undefined ? "Add model" : "Edit model"}>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block">
          <span className={cn(settingsTextLabel, "mb-1 block")}>Model name</span>
          <input
            value={form.name}
            maxLength={MODEL_LIMITS.name}
            onChange={(event) => setForm({ ...form, name: event.target.value })}
            className={settingsInputClass}
          />
        </label>
        <label className="block">
          <span className={cn(settingsTextLabel, "mb-1 block")}>Provider</span>
          <input
            value={form.provider_name}
            maxLength={MODEL_LIMITS.providerName}
            onChange={(event) => setForm({ ...form, provider_name: event.target.value })}
            className={settingsInputClass}
          />
        </label>
      </div>
      <label className="block">
        <span className={cn(settingsTextLabel, "mb-1 block")}>Provider type</span>
        <select
          value={form.provider_type}
          onChange={(event) => setForm({ ...form, provider_type: event.target.value as ProviderType })}
          className={settingsInputClass}
        >
          {PROVIDER_TYPES.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      <fieldset>
        <legend className={cn(settingsTextLabel, "mb-1")}>Input types</legend>
        <div className="flex flex-wrap gap-3">
          {INPUT_TYPES.map((option) => (
            <label key={option.value} className="flex items-center gap-1.5 text-sm text-[var(--fb-brain-text)]">
              <input
                type="checkbox"
                checked={form.supported_input_types.includes(option.value)}
                onChange={() => toggleInput(option.value)}
              />
              {option.label}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="block">
        <span className={cn(settingsTextLabel, "mb-1 block")}>Capabilities (comma separated)</span>
        <input
          value={form.capabilities}
          onChange={(event) => setForm({ ...form, capabilities: event.target.value })}
          placeholder="generate_text, summarize"
          className={settingsInputClass}
        />
      </label>
      {error ? <SettingsError>{error}</SettingsError> : null}
      <div className="flex gap-2">
        <button type="button" className={settingsBtnSecondary} onClick={onCancel} disabled={save.isPending}>
          Cancel
        </button>
        <button type="submit" className={settingsBtnPrimary} disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save model"}
        </button>
      </div>
    </form>
  );
}
