"use client";

import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";
import {
  useIsMutating,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  ArrowUpRight,
  ChevronDown,
  CircleAlert,
  FileText,
} from "lucide-react";
import { formatIsoDate } from "@/lib/v2-api";
import { internDashboardKey } from "@/components/v2/internDashboardApi";
import {
  STATUS_LABEL,
  fetchMasterclassesAssignedToMe,
  masterclassErrorMessage,
  masterclassKeys,
  updateMasterclassProgress,
  type AssignedMasterclassesResponse,
  type MasterclassAssignmentApi,
  type MasterclassProgressPayload,
  type MasterclassStatus,
} from "./masterclassApi";

type SortOrder = "asc" | "desc";

const COLUMN_COUNT = 6;

const SKELETON_ROWS = [
  { title: "w-[60%]" },
  { title: "w-[52%]" },
  { title: "w-[68%]" },
  { title: "w-[56%]" },
  { title: "w-[60%]" },
];

const STATUS_BADGE_CLASS: Record<MasterclassStatus, string> = {
  not_started:
    "border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface-raised)] text-[var(--fb-v2-text-muted)]",
  in_progress:
    "border-transparent bg-[var(--fb-v2-warning-subtle)] text-[var(--fb-v2-warning)]",
  completed:
    "border-transparent bg-[var(--fb-v2-success-subtle)] text-[var(--fb-v2-success)]",
};

const CONTROL_CLASS =
  "h-9 rounded-[5px] border border-[var(--fb-v2-input-border)] bg-[var(--fb-v2-input-bg)] px-3 text-[13px] text-[var(--fb-v2-text)] outline-none transition-colors hover:border-[var(--fb-v2-border)] focus-visible:border-[var(--fb-v2-focus-ring)] focus-visible:ring-2 focus-visible:ring-[var(--fb-v2-accent-subtle)] disabled:cursor-not-allowed disabled:opacity-60";

/** The current user's assigned masterclasses for the top-level /masterclass route. */
export function MasterclassOverview() {
  const [sortOrder, setSortOrder] = useState<SortOrder>("asc");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState("");

  const { data, isPending, isError, refetch, isRefetching } = useQuery({
    queryKey: masterclassKeys.assignedToMe,
    queryFn: fetchMasterclassesAssignedToMe,
  });

  // Only one editor is open at a time, so any pending progress save belongs to
  // it. While it is in flight every row toggle is disabled: switching rows
  // would unmount the editor and its result (or error) would be lost.
  const isSavingProgress =
    useIsMutating({ mutationKey: masterclassKeys.progress }) > 0;

  const items = useMemo(() => data?.results ?? [], [data]);

  const sortedMasterclasses = useMemo(
    () =>
      [...items].sort((a, b) =>
        sortOrder === "asc"
          ? a.masterclass.name.localeCompare(b.masterclass.name)
          : b.masterclass.name.localeCompare(a.masterclass.name)
      ),
    [items, sortOrder]
  );

  const isLoading = isPending;
  // A failed background refetch keeps the last good data in the cache (status
  // "error" with data still set). Keep showing that data with a small banner;
  // the full-page error is only for when nothing has loaded yet.
  const hasData = data !== undefined;
  const showLoadError = isError && !hasData;
  const showRefreshError = isError && hasData;
  const count = data?.count ?? 0;
  const isEmpty = hasData && items.length === 0;
  const showTable = isLoading || (hasData && !isEmpty);

  return (
    <main className="flex h-full w-full flex-col p-5 sm:p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--fb-v2-heading)]">
          Masterclasses
        </h1>
        <p className="mt-1 text-sm text-[var(--fb-v2-text-muted)]">
          Masterclasses assigned to you and your progress. Each one opens in
          Notion
        </p>
      </div>

      <div className="mb-4 mt-6 flex flex-wrap items-center justify-between gap-3">
        <p className="text-xl text-[var(--fb-v2-text-muted)]">
          {count} {count === 1 ? "Masterclass" : "Masterclasses"}
        </p>

        {showTable && (
          <div className="flex items-center gap-2 text-[13px] text-[var(--fb-v2-text-muted)]">
            <span>Sort by</span>

            <label className="relative inline-flex items-center">
              <select
                aria-label="Sort masterclasses"
                value={sortOrder}
                disabled={isLoading}
                onChange={(event) =>
                  setSortOrder(event.target.value as SortOrder)
                }
                className={`${CONTROL_CLASS} min-w-[110px] appearance-none py-1.5 pr-8 [&>option]:bg-[var(--fb-v2-input-bg)] [&>option]:text-[var(--fb-v2-text)]`}
              >
                <option value="asc">Title (A-Z)</option>
                <option value="desc">Title (Z-A)</option>
              </select>

              <ChevronDown
                className="pointer-events-none absolute right-2.5 text-[var(--fb-v2-text-muted)]"
                size={14}
                strokeWidth={2}
                aria-hidden="true"
              />
            </label>
          </div>
        )}
      </div>

      {/* Polite announcement for screen readers after a successful save. */}
      <p role="status" aria-live="polite" className="sr-only">
        {announcement}
      </p>

      {showRefreshError && (
        <div
          role="alert"
          className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface-raised)] px-4 py-2.5 text-[13px] text-[var(--fb-v2-text)]"
        >
          <span className="inline-flex items-center gap-2">
            <CircleAlert
              size={16}
              strokeWidth={1.75}
              aria-hidden="true"
              className="text-[var(--fb-v2-error)]"
            />
            Couldn&apos;t refresh. Showing the last loaded data.
          </span>
          <button
            type="button"
            onClick={() => void refetch()}
            disabled={isRefetching}
            className="inline-flex h-8 items-center rounded-[5px] border border-[var(--fb-v2-border)] px-3 text-[12px] font-medium text-[var(--fb-v2-text)] transition-colors hover:bg-[var(--fb-v2-surface)] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isRefetching ? "Retrying…" : "Retry"}
          </button>
        </div>
      )}

      {showTable && (
        <div
          className="overflow-x-auto rounded-[22px] border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface)]"
          aria-busy={isLoading}
        >
          <table className="w-full min-w-[760px] table-fixed border-collapse text-left text-[13px]">
            <caption className="sr-only">
              Masterclasses assigned to you with status, progress, due date
              and Notion page
            </caption>

            <colgroup>
              <col />
              <col className="w-[130px]" />
              <col className="w-[170px]" />
              <col className="w-[120px]" />
              <col className="w-[150px]" />
              <col className="w-[96px]" />
            </colgroup>

            <thead className="bg-[var(--fb-v2-surface-raised)] text-xs font-medium uppercase tracking-wide text-[var(--fb-v2-text-muted)]">
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">
                  Title
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Status
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Progress
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Due date
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Notion Page
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>

            <tbody className="divide-y divide-[var(--fb-v2-divider)]">
              {isLoading
                ? SKELETON_ROWS.map((row, index) => (
                    <tr key={index} className="h-14" data-testid="masterclass-skeleton-row">
                      <td className="px-4">
                        <div
                          className={`h-2 animate-pulse rounded-full bg-[var(--fb-v2-border)] ${row.title}`}
                        />
                      </td>
                      {Array.from({ length: COLUMN_COUNT - 1 }, (_, cell) => (
                        <td key={cell} className="px-4">
                          <div className="h-2 w-[64px] animate-pulse rounded-full bg-[var(--fb-v2-border)]" />
                        </td>
                      ))}
                    </tr>
                  ))
                : sortedMasterclasses.map((assignment) => (
                    <MasterclassRow
                      // id is null for team-linked rows, so key on the Notion id.
                      key={assignment.masterclass.notion_id}
                      assignment={assignment}
                      isEditing={editingId === assignment.masterclass.notion_id}
                      toggleDisabled={isSavingProgress}
                      onEdit={() => {
                        setAnnouncement("");
                        setEditingId(assignment.masterclass.notion_id);
                      }}
                      // Close only this row's editor, never one opened since.
                      onClose={() =>
                        setEditingId((current) =>
                          current === assignment.masterclass.notion_id
                            ? null
                            : current
                        )
                      }
                      onSaved={() =>
                        setAnnouncement(
                          `Progress saved for ${assignment.masterclass.name}.`
                        )
                      }
                    />
                  ))}
            </tbody>
          </table>
        </div>
      )}

      {isEmpty && (
        <StateCard
          icon={<FileText size={20} strokeWidth={1.75} aria-hidden="true" />}
          title="No masterclasses assigned to you yet"
          description="When a masterclass is assigned to you, it will show up here with a link to its Notion page"
        />
      )}

      {showLoadError && (
        <StateCard
          role="alert"
          icon={
            <CircleAlert size={20} strokeWidth={1.75} aria-hidden="true" />
          }
          title="We couldn't load your masterclasses"
          description="Check your connection and try again."
          action={
            <button
              type="button"
              onClick={() => void refetch()}
              disabled={isRefetching}
              className="mt-4 inline-flex h-9 items-center rounded-[5px] bg-[var(--fb-v2-accent)] px-4 text-[13px] font-medium text-[var(--fb-v2-on-accent)] transition-colors hover:bg-[var(--fb-v2-accent-hover)] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isRefetching ? "Retrying…" : "Try again"}
            </button>
          }
        />
      )}
    </main>
  );
}

function MasterclassRow({
  assignment,
  isEditing,
  toggleDisabled,
  onEdit,
  onClose,
  onSaved,
}: {
  assignment: MasterclassAssignmentApi;
  isEditing: boolean;
  toggleDisabled: boolean;
  onEdit: () => void;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { masterclass } = assignment;
  const editorId = useId();
  const toggleRef = useRef<HTMLButtonElement>(null);
  // Set when the editor closes itself (Save or Cancel), so focus goes back to
  // this row's Update button instead of falling to <body> when the form
  // unmounts. Not set when the editor closes because another row was opened.
  const returnFocusRef = useRef(false);

  useEffect(() => {
    // The toggle stays disabled until the save settles and a disabled button
    // cannot take focus, so wait for both the close and the re-enable.
    if (returnFocusRef.current && !isEditing && !toggleDisabled) {
      returnFocusRef.current = false;
      toggleRef.current?.focus();
    }
  }, [isEditing, toggleDisabled]);

  function closeEditor() {
    returnFocusRef.current = true;
    onClose();
  }

  return (
    <>
      <tr className="h-14 transition-colors hover:bg-[var(--fb-v2-page-bg)]">
        <td className="break-words px-4 font-medium text-[var(--fb-v2-heading)]">
          {masterclass.name}
        </td>

        <td className="px-4">
          <span
            className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[12px] font-medium ${STATUS_BADGE_CLASS[assignment.status]}`}
          >
            {STATUS_LABEL[assignment.status]}
          </span>
        </td>

        <td className="px-4">
          <ProgressMeter value={assignment.progress} label={masterclass.name} />
        </td>

        <td className="px-4 text-[var(--fb-v2-text)]">
          {assignment.due_date ? (
            <time dateTime={assignment.due_date}>
              {formatIsoDate(assignment.due_date)}
            </time>
          ) : (
            <span className="text-[var(--fb-v2-text-muted)]">—</span>
          )}
        </td>

        <td className="px-4">
          {masterclass.url ? (
            <a
              href={masterclass.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-medium text-[var(--fb-masterclass-notion-link)] hover:underline"
            >
              Open in Notion
              <ArrowUpRight size={14} strokeWidth={2} aria-hidden="true" />
            </a>
          ) : (
            <span className="text-[var(--fb-v2-text-muted)]">
              Link unavailable
            </span>
          )}
        </td>

        <td className="px-4">
          <button
            ref={toggleRef}
            type="button"
            onClick={isEditing ? onClose : onEdit}
            disabled={toggleDisabled}
            aria-expanded={isEditing}
            aria-controls={isEditing ? editorId : undefined}
            aria-label={`${isEditing ? "Close progress editor for" : "Update progress for"} ${masterclass.name}`}
            className="inline-flex h-8 items-center rounded-[5px] border border-[var(--fb-v2-border)] px-3 text-[12px] font-medium text-[var(--fb-v2-text)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--fb-v2-accent-subtle)] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isEditing ? "Close" : "Update"}
          </button>
        </td>
      </tr>

      {isEditing && (
        <tr className="bg-[var(--fb-v2-surface-raised)]">
          <td colSpan={COLUMN_COUNT} className="px-4 py-3">
            <ProgressEditor
              id={editorId}
              assignment={assignment}
              onDone={closeEditor}
              onSaved={onSaved}
            />
          </td>
        </tr>
      )}
    </>
  );
}

function ProgressMeter({ value, label }: { value: number; label: string }) {
  const pct = Math.max(0, Math.min(100, value));

  return (
    <div className="flex items-center gap-2">
      <div
        role="progressbar"
        aria-label={`${label} progress`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        className="h-1.5 flex-1 overflow-hidden rounded-full bg-[var(--fb-v2-border)]"
      >
        <div
          className="h-full rounded-full bg-[var(--fb-v2-accent)] transition-[width]"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="w-10 text-right tabular-nums text-[var(--fb-v2-text-muted)]">
        {pct}%
      </span>
    </div>
  );
}

/**
 * Inline form for the intern's own status/progress. Changes are only shown in
 * the table after the server confirms them (no optimistic write), so a 400 or
 * 404 never leaves the list showing a value the backend rejected.
 */
function ProgressEditor({
  id,
  assignment,
  onDone,
  onSaved,
}: {
  id: string;
  assignment: MasterclassAssignmentApi;
  onDone: () => void;
  onSaved: () => void;
}) {
  const queryClient = useQueryClient();
  const { masterclass } = assignment;
  const [status, setStatus] = useState<MasterclassStatus>(assignment.status);
  const [progress, setProgress] = useState<string>(String(assignment.progress));
  const [clientError, setClientError] = useState<string | null>(null);

  // Hook-level callbacks run even if this editor has unmounted, so they only
  // touch the query cache. Closing the editor lives in mutate()'s own
  // onSuccess below, which TanStack skips once the component is gone.
  const mutation = useMutation({
    mutationKey: [...masterclassKeys.progress, masterclass.notion_id],
    mutationFn: (payload: MasterclassProgressPayload) =>
      updateMasterclassProgress(masterclass.notion_id, payload),
    onSuccess: (updated) => {
      // Swap the saved row into the cached list right away; the PATCH response
      // has no assignment_source, and a row now exists, so it is "explicit".
      queryClient.setQueryData<AssignedMasterclassesResponse>(
        masterclassKeys.assignedToMe,
        (current) =>
          current && {
            ...current,
            results: current.results.map((item) =>
              item.masterclass.notion_id === masterclass.notion_id
                ? { ...item, ...updated, assignment_source: "explicit" }
                : item
            ),
          }
      );
      void queryClient.invalidateQueries({ queryKey: masterclassKeys.all });
      // Keep the intern dashboard's learning card in step with this page.
      void queryClient.invalidateQueries({ queryKey: internDashboardKey });
    },
  });

  // The backend pins progress for two statuses: not_started = 0, completed = 100.
  const progressLocked = status !== "in_progress";

  function handleStatusChange(next: MasterclassStatus) {
    setStatus(next);
    setClientError(null);
    if (next === "completed") setProgress("100");
    else if (next === "not_started") setProgress("0");
    else if (Number(progress) >= 100) setProgress("99");
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = Number(progress);

    if (progress.trim() === "" || !Number.isInteger(value) || value < 0) {
      setClientError("Progress must be a whole number from 0 to 99.");
      return;
    }
    if (status === "in_progress" && value > 99) {
      setClientError("Mark the masterclass completed to record 100% progress.");
      return;
    }

    setClientError(null);
    mutation.mutate(
      { status, progress: value },
      {
        onSuccess: () => {
          onSaved();
          onDone();
        },
      }
    );
  }

  const errorMessage =
    clientError ?? (mutation.isError ? masterclassErrorMessage(mutation.error) : null);
  const isSaving = mutation.isPending;

  return (
    <form
      id={id}
      onSubmit={handleSubmit}
      noValidate
      aria-busy={isSaving}
      aria-label={`Update progress for ${masterclass.name}`}
      className="flex flex-wrap items-end gap-3"
    >
      <label className="flex flex-col gap-1 text-[12px] text-[var(--fb-v2-text-muted)]">
        Status
        <select
          aria-label={`Status for ${masterclass.name}`}
          value={status}
          disabled={isSaving}
          onChange={(event) =>
            handleStatusChange(event.target.value as MasterclassStatus)
          }
          className={`${CONTROL_CLASS} min-w-[140px] [&>option]:bg-[var(--fb-v2-input-bg)] [&>option]:text-[var(--fb-v2-text)]`}
        >
          {(Object.keys(STATUS_LABEL) as MasterclassStatus[]).map((value) => (
            <option key={value} value={value}>
              {STATUS_LABEL[value]}
            </option>
          ))}
        </select>
      </label>

      <label className="flex flex-col gap-1 text-[12px] text-[var(--fb-v2-text-muted)]">
        Progress (%)
        <input
          type="number"
          inputMode="numeric"
          aria-label={`Progress for ${masterclass.name}`}
          min={0}
          max={progressLocked ? 100 : 99}
          step={1}
          value={progress}
          readOnly={progressLocked}
          disabled={isSaving}
          onChange={(event) => {
            setProgress(event.target.value);
            setClientError(null);
          }}
          className={`${CONTROL_CLASS} w-[96px] read-only:opacity-70`}
        />
      </label>

      <div className="flex items-center gap-2">
        <button
          type="submit"
          disabled={isSaving}
          className="inline-flex h-9 items-center rounded-[5px] bg-[var(--fb-v2-accent)] px-4 text-[13px] font-medium text-[var(--fb-v2-on-accent)] transition-colors hover:bg-[var(--fb-v2-accent-hover)] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isSaving ? "Saving…" : "Save"}
        </button>
        <button
          type="button"
          onClick={onDone}
          disabled={isSaving}
          className="inline-flex h-9 items-center rounded-[5px] border border-[var(--fb-v2-border)] px-4 text-[13px] font-medium text-[var(--fb-v2-text)] transition-colors hover:bg-[var(--fb-v2-surface)] disabled:cursor-not-allowed disabled:opacity-60"
        >
          Cancel
        </button>
      </div>

      {errorMessage && (
        <p role="alert" className="basis-full text-[12px] text-[var(--fb-v2-error)]">
          {errorMessage}
        </p>
      )}
    </form>
  );
}

function StateCard({
  icon,
  title,
  description,
  role,
  action,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  role?: "alert";
  action?: React.ReactNode;
}) {
  return (
    <div
      role={role}
      className="flex min-h-[340px] flex-1 flex-col items-center justify-center gap-1 rounded-xl border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface-raised)] px-6 py-10 text-center"
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-[var(--fb-v2-accent-subtle)] text-[var(--fb-masterclass-notion-link)]">
        {icon}
      </div>

      <h2 className="text-sm font-semibold text-[var(--fb-v2-heading)]">
        {title}
      </h2>

      <p className="max-w-[420px] text-[12px] leading-relaxed text-[var(--fb-v2-text-muted)]">
        {description}
      </p>

      {action}
    </div>
  );
}
