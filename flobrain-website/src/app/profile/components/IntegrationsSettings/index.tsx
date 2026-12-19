"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";
import { fetchNotionStatus, integrationKeys, triggerNotionSync } from "@/lib/api/integrations";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import { settingsBtnPrimary, settingsBtnSecondary, settingsCardClass, settingsTextLabel, settingsTextMuted } from "../settings-styles";
import { SettingsError, SettingsNotice } from "../ConfirmButton";

function formatWhen(value: string | null): string {
  if (!value) return "Never";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

/** Notion sync status and manual sync trigger (workspace admins only). */
export default function IntegrationsSettings() {
  const queryClient = useQueryClient();
  const status = useQuery({ queryKey: integrationKeys.notionStatus, queryFn: fetchNotionStatus, retry: false });
  const [full, setFull] = useState(false);
  const sync = useMutation({
    mutationFn: () => triggerNotionSync(full),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: integrationKeys.notionStatus }),
  });

  if (status.isPending) return <p className={settingsTextMuted}>Loading Notion status…</p>;
  if (status.isError) {
    if (apiErrorStatus(status.error) === 403) {
      return <p className={settingsTextMuted}>Only workspace admins can manage integrations.</p>;
    }
    return (
      <div className="space-y-2">
        <SettingsError>{apiErrorMessage(status.error, "Couldn't load the Notion status.")}</SettingsError>
        <button type="button" className={settingsBtnSecondary} onClick={() => void status.refetch()}>
          Retry
        </button>
      </div>
    );
  }

  const { enabled, sources, counts } = status.data;

  return (
    <div className="space-y-5">
      <div className={cn(settingsCardClass, "space-y-1")}>
        <h3 className={settingsTextLabel}>Notion</h3>
        <p className={settingsTextMuted}>
          {enabled ? "Connected. Teams, members and tasks sync from Notion." : "Not configured on the server."}
        </p>
        <p className={settingsTextMuted}>
          {counts.teams} teams · {counts.members} members ({counts.members_linked_to_users} linked to accounts) · {counts.tasks} tasks
        </p>
      </div>

      <section aria-label="Sync sources" className="space-y-2">
        {sources.length === 0 ? (
          <p className={settingsTextMuted}>No sync has run yet.</p>
        ) : (
          sources.map((source) => (
            <div key={source.source} className={cn(settingsCardClass, "space-y-1 text-sm")}>
              <p className="font-medium capitalize text-[var(--fb-brain-heading)]">{source.source}</p>
              <p className={settingsTextMuted}>
                Last success: {formatWhen(source.last_success_at)} · last run: {formatWhen(source.last_started_at)} · items:{" "}
                {source.last_count}
              </p>
              {source.last_error ? <p className="text-[var(--fb-brain-error)]">Last error: {source.last_error}</p> : null}
            </div>
          ))
        )}
      </section>

      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm text-[var(--fb-brain-text)]">
          <input type="checkbox" checked={full} onChange={(event) => setFull(event.target.checked)} />
          Full resync
        </label>
        <button
          type="button"
          className={cn("flex items-center gap-2", settingsBtnPrimary)}
          disabled={!enabled || sync.isPending}
          onClick={() => sync.mutate()}
        >
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          {sync.isPending ? "Queuing…" : "Sync now"}
        </button>
      </div>
      {sync.isSuccess ? <SettingsNotice>{sync.data.detail}</SettingsNotice> : null}
      {sync.isError ? <SettingsError>{apiErrorMessage(sync.error, "Couldn't start the sync.")}</SettingsError> : null}
    </div>
  );
}
