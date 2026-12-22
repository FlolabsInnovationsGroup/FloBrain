"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { cn } from "@/lib/utils";
import {
  createPreference,
  deletePreference,
  fetchPreferences,
  fetchPresets,
  settingsKeys,
  updatePreference,
} from "@/lib/api/settings";
import { settingsBtnPrimary, settingsBtnSecondary, settingsCardClass, settingsTextLabel, settingsTextMuted } from "../settings-styles";
import { ConfirmButton, SettingsError, SettingsNotice } from "../ConfirmButton";
import { apiErrorMessage } from "@/lib/api/common";

/** Pick a preference preset (GET presets, POST/PATCH/DELETE own preference). */
export default function PreferencesSettings() {
  const queryClient = useQueryClient();
  const presets = useQuery({ queryKey: settingsKeys.presets, queryFn: fetchPresets });
  const prefs = useQuery({ queryKey: settingsKeys.preferences, queryFn: fetchPreferences });
  const current = prefs.data?.[0] ?? null;
  const [choice, setChoice] = useState<string | null>(null);
  const selected = choice ?? current?.preset ?? "";
  const [message, setMessage] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () => {
      const preset = selected || null;
      return current ? updatePreference(current.id, { preset }) : createPreference({ preset });
    },
    onSuccess: () => {
      setMessage("Preferences saved.");
      setChoice(null);
      void queryClient.invalidateQueries({ queryKey: settingsKeys.preferences });
    },
  });

  const reset = useMutation({
    mutationFn: () => deletePreference((current as NonNullable<typeof current>).id),
    onSuccess: () => {
      setMessage("Preferences reset to defaults.");
      setChoice(null);
      void queryClient.invalidateQueries({ queryKey: settingsKeys.preferences });
    },
  });

  if (presets.isPending || prefs.isPending) {
    return <p className={settingsTextMuted}>Loading preferences…</p>;
  }
  if (presets.isError || prefs.isError) {
    return (
      <div className="space-y-3">
        <SettingsError>{apiErrorMessage(presets.error ?? prefs.error, "Couldn't load your preferences.")}</SettingsError>
        <button
          type="button"
          className={settingsBtnSecondary}
          onClick={() => {
            void presets.refetch();
            void prefs.refetch();
          }}
        >
          Retry
        </button>
      </div>
    );
  }

  const dirty = selected !== (current?.preset ?? "");
  const overrideKeys = Object.keys(current?.overrides ?? {});

  return (
    <div className="space-y-5">
      <p className={settingsTextMuted}>Choose a preset to set how FloBrain behaves for you.</p>

      {current?.preset_detail ? (
        <p className={settingsTextMuted} data-testid="current-preset">
          Current preset:{" "}
          <span className="font-medium text-[var(--fb-brain-heading)]">
            {current.preset_detail.name || "Unnamed preset"}
          </span>
        </p>
      ) : null}

      {presets.data.length === 0 ? (
        <div className={settingsCardClass}>
          <p className={settingsTextMuted}>No presets are available yet.</p>
        </div>
      ) : (
        <fieldset className="space-y-2">
          <legend className={cn(settingsTextLabel, "mb-2")}>Preset</legend>
          <label className={cn(settingsCardClass, "flex cursor-pointer items-start gap-3")}>
            <input
              type="radio"
              name="preset"
              value=""
              checked={selected === ""}
              onChange={() => {
                setChoice("");
                setMessage(null);
              }}
              className="mt-1"
            />
            <span>
              <span className="block font-medium text-[var(--fb-brain-heading)]">Default</span>
              <span className={settingsTextMuted}>No preset.</span>
            </span>
          </label>
          {presets.data.map((preset) => (
            <label key={preset.id} className={cn(settingsCardClass, "flex cursor-pointer items-start gap-3")}>
              <input
                type="radio"
                name="preset"
                value={preset.id}
                checked={selected === preset.id}
                onChange={() => {
                  setChoice(preset.id);
                  setMessage(null);
                }}
                className="mt-1"
              />
              <span>
                <span className="block font-medium text-[var(--fb-brain-heading)]">{preset.name || "Unnamed preset"}</span>
                {preset.description ? <span className={settingsTextMuted}>{preset.description}</span> : null}
              </span>
            </label>
          ))}
        </fieldset>
      )}

      {overrideKeys.length > 0 ? (
        <p className={settingsTextMuted}>Custom overrides: {overrideKeys.join(", ")}</p>
      ) : null}

      {save.isError ? <SettingsError>{apiErrorMessage(save.error, "Couldn't save your preferences.")}</SettingsError> : null}
      {reset.isError ? <SettingsError>{apiErrorMessage(reset.error, "Couldn't reset your preferences.")}</SettingsError> : null}
      {message ? <SettingsNotice>{message}</SettingsNotice> : null}

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          className={settingsBtnPrimary}
          disabled={!dirty || save.isPending || presets.data.length === 0}
          onClick={() => {
            setMessage(null);
            save.mutate();
          }}
        >
          {save.isPending ? "Saving…" : "Save preferences"}
        </button>
        {current ? (
          <ConfirmButton
            label="Reset to defaults"
            confirmLabel="Reset"
            question="Remove your saved preferences?"
            busy={reset.isPending}
            onConfirm={() => {
              setMessage(null);
              reset.mutate();
            }}
          />
        ) : null}
      </div>
    </div>
  );
}
