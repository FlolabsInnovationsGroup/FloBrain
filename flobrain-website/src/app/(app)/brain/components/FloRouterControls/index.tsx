"use client";

import type { RouterMode } from "@/types/chat";
import { ROUTER_MODES, formatCost, formatPassRate, type SuggestResult } from "../../lib/florouter";

export type ModelPickerState = {
  prompt: string;
  loading: boolean;
  error?: string;
  result?: SuggestResult;
};

interface FloRouterControlsProps {
  /** undefined while the first health check runs */
  available: boolean | undefined;
  mode: RouterMode;
  onModeChange: (mode: RouterMode) => void;
  autoPilot: boolean;
  onAutoPilotChange: (on: boolean) => void;
  picker: ModelPickerState | null;
  onPick: (model: string) => void;
  onCancelPick: () => void;
  disabled?: boolean;
}

function ModelPicker({
  picker,
  onPick,
  onCancel,
}: {
  picker: ModelPickerState;
  onPick: (model: string) => void;
  onCancel: () => void;
}) {
  const { result } = picker;
  return (
    <section aria-label="Suggested models" className="fb-brain-surface mb-2 rounded-xl border p-3">
      <div className="mb-2 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-medium text-[var(--fb-brain-heading)]">Pick a model</p>
          <p className="truncate text-xs text-[var(--fb-brain-text-subtle)]" title={picker.prompt}>
            {result
              ? `${result.task_type.replace(/_/g, " ")} · ${result.difficulty} · "${picker.prompt}"`
              : `"${picker.prompt}"`}
          </p>
        </div>
        <button
          type="button"
          onClick={onCancel}
          className="shrink-0 rounded-md px-2 py-1 text-xs text-[var(--fb-brain-text-muted)] hover:bg-[var(--fb-brain-surface-bg)] hover:text-[var(--fb-brain-heading)]"
        >
          Cancel
        </button>
      </div>

      {picker.loading && (
        <p className="py-2 text-xs text-[var(--fb-brain-text-subtle)]">Ranking models…</p>
      )}
      {picker.error && (
        <p role="alert" className="py-2 text-xs" style={{ color: "var(--fb-brain-error)" }}>
          {picker.error}
        </p>
      )}
      {result && (
        <ol className="space-y-1.5">
          {result.suggestions.map((s) => (
            <li key={s.model}>
              <button
                type="button"
                onClick={() => onPick(s.model)}
                aria-label={`Send to ${s.model}`}
                className="w-full rounded-lg border border-[var(--fb-brain-surface-border)] px-3 py-2 text-left transition-colors hover:bg-[var(--fb-brain-surface-bg)]"
              >
                <span className="flex items-center justify-between gap-3">
                  <span className="min-w-0 truncate text-sm text-[var(--fb-brain-heading)]">
                    <span className="mr-2 text-[var(--fb-brain-text-subtle)]">{s.position}.</span>
                    {s.model}
                    {s.model === result.pick && (
                      <span className="ml-2 text-[11px] text-[var(--fb-brain-accent)]">
                        router&apos;s pick
                      </span>
                    )}
                  </span>
                  <span className="shrink-0 text-[11px] tabular-nums text-[var(--fb-brain-text-muted)]">
                    {formatPassRate(s.pass_rate)} pass · {formatCost(s.cost_per_request_usd)}/req
                  </span>
                </span>
                <span className="mt-0.5 block text-[11px] text-[var(--fb-brain-text-subtle)]">
                  {s.reason}
                </span>
              </button>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

/**
 * FloRouter controls for the Brain composer: Eco | Normal | Max mode and the
 * Auto-pilot switch. With Auto-pilot off, the ranked model picker shows here.
 */
export default function FloRouterControls({
  available,
  mode,
  onModeChange,
  autoPilot,
  onAutoPilotChange,
  picker,
  onPick,
  onCancelPick,
  disabled = false,
}: FloRouterControlsProps) {
  if (available === undefined) return null;

  if (!available) {
    return (
      <div className="mx-auto w-full max-w-4xl px-3 sm:px-4 lg:px-6">
        <p className="pt-2 text-[11px] text-[var(--fb-brain-text-subtle)]" role="status">
          FloRouter is offline. Using standard replies.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-4xl px-3 pt-2 sm:px-4 lg:px-6">
      {picker && <ModelPicker picker={picker} onPick={onPick} onCancel={onCancelPick} />}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div
          role="radiogroup"
          aria-label="Effort mode"
          className="inline-flex rounded-full border border-[var(--fb-brain-surface-border)] p-0.5"
        >
          {ROUTER_MODES.map((m) => {
            const selected = m.value === mode;
            return (
              <button
                key={m.value}
                type="button"
                role="radio"
                aria-checked={selected}
                disabled={disabled}
                onClick={() => onModeChange(m.value)}
                className={`rounded-full px-3 py-1 text-xs font-medium transition-colors disabled:opacity-50 ${
                  selected
                    ? "text-white"
                    : "text-[var(--fb-brain-text-muted)] hover:text-[var(--fb-brain-heading)]"
                }`}
                style={selected ? { background: "var(--fb-brain-btn)" } : undefined}
              >
                {m.label}
              </button>
            );
          })}
        </div>

        <span className="inline-flex items-center gap-2 text-xs text-[var(--fb-brain-text-muted)]">
          <button
            type="button"
            role="switch"
            aria-checked={autoPilot}
            aria-label="Auto-pilot"
            disabled={disabled}
            onClick={() => onAutoPilotChange(!autoPilot)}
            className={`relative inline-flex h-5 w-9 items-center rounded-full p-0.5 transition-colors disabled:opacity-50 ${
              autoPilot ? "bg-[var(--fb-brain-btn)]" : "bg-[var(--fb-brain-track)]"
            }`}
          >
            <span
              className={`h-4 w-4 rounded-full bg-white transition-transform duration-200 ${
                autoPilot ? "translate-x-4" : "translate-x-0"
              }`}
            />
          </button>
          Auto-pilot
        </span>

        <span className="text-[11px] text-[var(--fb-brain-text-subtle)]">
          {autoPilot ? "FloRouter picks the model" : "You pick from the top 5"}
        </span>
      </div>
    </div>
  );
}
