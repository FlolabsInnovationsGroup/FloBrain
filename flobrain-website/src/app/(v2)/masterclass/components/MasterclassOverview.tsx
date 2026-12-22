"use client";

import { useMemo, useState, type FormEvent, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as Dialog from "@radix-ui/react-dialog";
import { ArrowUpRight, ChevronDown, CircleAlert, FileText, Search, UserPlus, X } from "lucide-react";
import {
  MASTERCLASS_STATUSES,
  MAX_ASSIGNEES,
  assignMasterclass,
  fetchAssignedMasterclasses,
  fetchMasterclasses,
  masterclassKeys,
  normalizeProgress,
  safeHttpUrl,
  updateMasterclassProgress,
  type MasterclassApi,
  type MasterclassAssignmentApi,
  type MasterclassStatus,
} from "@/lib/api/masterclasses";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import { leadershipKeys } from "@/lib/api/leadership";
import { fetchUserDirectory, usersKeys } from "@/lib/api/users";
import { formatIsoDate } from "@/lib/v2-api";

type SortOrder = "asc" | "desc";
type Tab = "assigned" | "all";

const PAGE_SIZE = 25;
const SKELETON_ROWS = ["w-[28%]", "w-[32%]", "w-[24%]", "w-[30%]", "w-[26%]"];

const fieldClass =
  "h-9 rounded-[5px] border border-[var(--fb-v2-input-border)] bg-[var(--fb-v2-input-bg)] px-3 text-[13px] text-[var(--fb-v2-text)] outline-none transition-colors focus-visible:border-[var(--fb-v2-focus-ring)] focus-visible:ring-2 focus-visible:ring-[var(--fb-v2-accent-subtle)] disabled:cursor-not-allowed disabled:opacity-60 [&>option]:bg-[var(--fb-v2-input-bg)]";
const primaryBtn =
  "inline-flex h-9 items-center gap-1.5 rounded-[5px] bg-[var(--fb-v2-accent)] px-3 text-[13px] font-medium text-[var(--fb-v2-on-accent)] transition-colors hover:bg-[var(--fb-v2-accent-hover)] disabled:cursor-not-allowed disabled:opacity-60";
const outlineBtn =
  "inline-flex h-9 items-center gap-1.5 rounded-[5px] border border-[var(--fb-v2-border)] px-3 text-[13px] font-medium text-[var(--fb-v2-text)] transition-colors hover:bg-[var(--fb-v2-surface-raised)] disabled:cursor-not-allowed disabled:opacity-60";

function sortByName<T>(items: T[], name: (item: T) => string, order: SortOrder): T[] {
  return [...items].sort((a, b) =>
    order === "asc" ? name(a).localeCompare(name(b)) : name(b).localeCompare(name(a))
  );
}

/** Masterclass hub: assigned list with progress, plus the full catalogue. */
export function MasterclassOverview() {
  const [tab, setTab] = useState<Tab>("assigned");
  const [sortOrder, setSortOrder] = useState<SortOrder>("asc");
  const [assignTarget, setAssignTarget] = useState<MasterclassApi | null>(null);
  const [canAssign, setCanAssign] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);

  return (
    <main className="flex h-full w-full flex-col p-5 sm:p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--fb-v2-heading)]">Masterclasses</h1>
        <p className="mt-1 text-sm text-[var(--fb-v2-text-muted)]">
          Masterclasses assigned to you. Each one opens in Notion
        </p>
      </div>

      <div className="mb-4 mt-6 flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label="Masterclass views" className="flex gap-1">
          {(
            [
              ["assigned", "Assigned to me"],
              ["all", "All masterclasses"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className={`h-9 rounded-[5px] px-3 text-[13px] font-medium transition-colors ${
                tab === id
                  ? "bg-[var(--fb-v2-accent-subtle)] text-[var(--fb-v2-heading)]"
                  : "text-[var(--fb-v2-text-muted)] hover:bg-[var(--fb-v2-surface-raised)]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 text-[13px] text-[var(--fb-v2-text-muted)]">
          <span>Sort by</span>
          <label className="relative inline-flex items-center">
            <select
              aria-label="Sort masterclasses"
              value={sortOrder}
              onChange={(event) => setSortOrder(event.target.value as SortOrder)}
              className={`${fieldClass} min-w-[110px] appearance-none pr-8`}
            >
              <option value="asc">Title (A-Z)</option>
              <option value="desc">Title (Z-A)</option>
            </select>
            <ChevronDown
              className="pointer-events-none absolute right-2.5 text-[var(--fb-v2-text-muted)]"
              size={14}
              aria-hidden="true"
            />
          </label>
        </div>
      </div>

      {notice ? (
        <p role="status" className="mb-3 rounded-[5px] bg-[var(--fb-v2-success-subtle)] px-3 py-2 text-[13px] text-[var(--fb-v2-success)]">
          {notice}
        </p>
      ) : null}

      {tab === "assigned" ? (
        <AssignedList sortOrder={sortOrder} />
      ) : (
        <CatalogueList
          sortOrder={sortOrder}
          canAssign={canAssign}
          onAssign={(masterclass) => {
            setNotice(null);
            setAssignTarget(masterclass);
          }}
        />
      )}

      <AssignDialog
        masterclass={assignTarget}
        onClose={() => setAssignTarget(null)}
        onForbidden={() => {
          setCanAssign(false);
          setAssignTarget(null);
          setNotice(null);
        }}
        onAssigned={(message) => {
          setAssignTarget(null);
          setNotice(message);
        }}
      />
    </main>
  );
}

// ─── Assigned to me ───────────────────────────────────────────────────────────

function AssignedList({ sortOrder }: { sortOrder: SortOrder }) {
  const assigned = useQuery({ queryKey: masterclassKeys.assigned, queryFn: fetchAssignedMasterclasses });
  const rows = useMemo(
    () => sortByName(assigned.data?.results ?? [], (row) => row.masterclass.name, sortOrder),
    [assigned.data, sortOrder]
  );

  if (assigned.isError) {
    return (
      <StateCard
        role="alert"
        icon={<CircleAlert size={20} strokeWidth={1.75} aria-hidden="true" />}
        title="We couldn't load your masterclasses"
        description={apiErrorMessage(assigned.error, "Check your connection and try again.")}
        action={
          <button type="button" className={outlineBtn} onClick={() => void assigned.refetch()}>
            Try again
          </button>
        }
      />
    );
  }

  if (assigned.isSuccess && rows.length === 0) {
    return (
      <StateCard
        icon={<FileText size={20} strokeWidth={1.75} aria-hidden="true" />}
        title="No masterclasses assigned to you yet"
        description="When a masterclass is assigned to you, it will show up here with a link to its Notion page"
      />
    );
  }

  return (
    <>
      <p className="mb-3 text-xl text-[var(--fb-v2-text-muted)]">{rows.length} Masterclasses</p>
      <TableShell
        caption="Masterclasses assigned to you, with progress and Notion links"
        busy={assigned.isPending}
        headers={["Title", "Status", "Progress", "Due", "Notion Page"]}
      >
        {assigned.isPending
          ? SKELETON_ROWS.map((width, index) => <SkeletonRow key={index} width={width} cells={5} />)
          : rows.map((row) => <AssignedRow key={row.masterclass.notion_id} row={row} />)}
      </TableShell>
    </>
  );
}

function AssignedRow({ row }: { row: MasterclassAssignmentApi }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<MasterclassStatus>(row.status);
  const [progress, setProgress] = useState(String(row.progress));
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: (next: { status: MasterclassStatus; progress: number }) =>
      updateMasterclassProgress(row.masterclass.notion_id, next.status, next.progress),
    onSuccess: (updated) => {
      setError(null);
      setStatus(updated.status);
      setProgress(String(updated.progress));
      void queryClient.invalidateQueries({ queryKey: masterclassKeys.assigned });
      // Keep the intern dashboard's learning card in step with this page.
      void queryClient.invalidateQueries({ queryKey: leadershipKeys.internDashboard });
    },
    onError: (err) => setError(apiErrorMessage(err, "Couldn't save your progress.")),
  });

  const numeric = Number(progress);
  // The backend rejects 100% while in progress: that is what "completed" is for.
  const maxProgress = status === "in_progress" ? 99 : 100;
  const progressValid =
    progress.trim() !== "" && Number.isInteger(numeric) && numeric >= 0 && numeric <= maxProgress;
  const normalized = normalizeProgress(status, progressValid ? numeric : 0);
  const dirty = normalized.status !== row.status || normalized.progress !== row.progress;
  const name = row.masterclass.name || "Untitled masterclass";

  return (
    <tr className="h-14 align-middle transition-colors hover:bg-[var(--fb-v2-page-bg)]">
      <td className="break-words px-4 py-2 font-medium text-[var(--fb-v2-heading)]">
        {name}
        {row.assigned_by_name ? (
          <span className="block text-[12px] font-normal text-[var(--fb-v2-text-muted)]">
            Assigned by {row.assigned_by_name}
          </span>
        ) : null}
      </td>
      <td className="px-4 py-2">
        <select
          aria-label={`Status of ${name}`}
          value={status}
          disabled={save.isPending}
          onChange={(event) => {
            const next = event.target.value as MasterclassStatus;
            setStatus(next);
            if (next === "completed") setProgress("100");
            if (next === "not_started") setProgress("0");
            if (next === "in_progress" && Number(progress) >= 100) setProgress("99");
          }}
          className={fieldClass}
        >
          {MASTERCLASS_STATUSES.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </td>
      <td className="px-4 py-2">
        <div className="flex items-center gap-2">
          <input
            type="number"
            min={0}
            max={maxProgress}
            step={1}
            inputMode="numeric"
            aria-label={`Progress of ${name} in percent`}
            aria-invalid={!progressValid || undefined}
            value={progress}
            disabled={save.isPending || status !== "in_progress"}
            onChange={(event) => setProgress(event.target.value)}
            className={`${fieldClass} w-20`}
          />
          <button
            type="button"
            className={primaryBtn}
            disabled={!dirty || !progressValid || save.isPending}
            onClick={() => save.mutate(normalized)}
          >
            {save.isPending ? "Saving…" : "Save"}
          </button>
        </div>
        {error ? (
          <p role="alert" className="mt-1 text-[12px] text-[var(--fb-v2-error)]">
            {error}
          </p>
        ) : !progressValid ? (
          <p className="mt-1 text-[12px] text-[var(--fb-v2-error)]">
            {status === "in_progress" && numeric === 100
              ? "Mark the masterclass completed to record 100% progress."
              : `Use a whole number from 0 to ${maxProgress}.`}
          </p>
        ) : null}
      </td>
      <td className="px-4 py-2 text-[var(--fb-v2-text-muted)]">{row.due_date ? formatIsoDate(row.due_date) : "—"}</td>
      <td className="px-4 py-2">
        <NotionLink url={row.masterclass.url} />
      </td>
    </tr>
  );
}

// ─── All masterclasses ────────────────────────────────────────────────────────

function CatalogueList({
  sortOrder,
  canAssign,
  onAssign,
}: {
  sortOrder: SortOrder;
  canAssign: boolean;
  onAssign: (masterclass: MasterclassApi) => void;
}) {
  const [searchText, setSearchText] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const query = { search, page, page_size: PAGE_SIZE };
  const list = useQuery({
    queryKey: masterclassKeys.list(query),
    queryFn: () => fetchMasterclasses(query),
    placeholderData: (previous) => previous,
  });
  const rows = useMemo(
    () => sortByName(list.data?.results ?? [], (row) => row.name, sortOrder),
    [list.data, sortOrder]
  );
  const pagination = list.data?.pagination;

  function submit(event: FormEvent) {
    event.preventDefault();
    setSearch(searchText.trim().slice(0, 100));
    setPage(1);
  }

  return (
    <>
      <form role="search" onSubmit={submit} className="mb-3 flex flex-wrap items-center gap-2">
        <input
          aria-label="Search masterclasses"
          placeholder="Search by title"
          maxLength={100}
          value={searchText}
          onChange={(event) => setSearchText(event.target.value)}
          className={`${fieldClass} w-full max-w-xs`}
        />
        <button type="submit" className={outlineBtn}>
          <Search size={14} aria-hidden="true" />
          Search
        </button>
        {pagination ? (
          <span className="ml-auto text-[13px] text-[var(--fb-v2-text-muted)]">{pagination.count} Masterclasses</span>
        ) : null}
      </form>

      {list.isError ? (
        <StateCard
          role="alert"
          icon={<CircleAlert size={20} strokeWidth={1.75} aria-hidden="true" />}
          title="We couldn't load masterclasses"
          description={apiErrorMessage(list.error, "Check your connection and try again.")}
          action={
            <button type="button" className={outlineBtn} onClick={() => void list.refetch()}>
              Try again
            </button>
          }
        />
      ) : list.isSuccess && rows.length === 0 ? (
        <StateCard
          icon={<FileText size={20} strokeWidth={1.75} aria-hidden="true" />}
          title={search ? "No masterclasses match your search" : "No masterclasses yet"}
          description={search ? "Try a different title." : "Masterclasses linked to your teams will show up here."}
        />
      ) : (
        <TableShell
          caption="Masterclasses you can see"
          busy={list.isPending}
          headers={canAssign ? ["Title", "Notion Page", "Assign"] : ["Title", "Notion Page"]}
        >
          {list.isPending
            ? SKELETON_ROWS.map((width, index) => (
                <SkeletonRow key={index} width={width} cells={canAssign ? 3 : 2} />
              ))
            : rows.map((row) => (
                <tr key={row.notion_id} className="h-14 transition-colors hover:bg-[var(--fb-v2-page-bg)]">
                  <td className="break-words px-4 font-medium text-[var(--fb-v2-heading)]">
                    {row.name || "Untitled masterclass"}
                  </td>
                  <td className="px-4">
                    <NotionLink url={row.url} />
                  </td>
                  {canAssign ? (
                    <td className="px-4">
                      <button
                        type="button"
                        className={outlineBtn}
                        aria-label={`Assign ${row.name || "masterclass"}`}
                        onClick={() => onAssign(row)}
                      >
                        <UserPlus size={14} aria-hidden="true" />
                        Assign
                      </button>
                    </td>
                  ) : null}
                </tr>
              ))}
        </TableShell>
      )}

      {pagination && pagination.total_pages > 1 ? (
        <nav aria-label="Masterclass pages" className="mt-3 flex items-center justify-end gap-2 text-[13px] text-[var(--fb-v2-text-muted)]">
          <button
            type="button"
            className={outlineBtn}
            disabled={!pagination.has_previous || list.isFetching}
            onClick={() => setPage((current) => Math.max(1, current - 1))}
          >
            Previous
          </button>
          <span>
            Page {pagination.page} of {pagination.total_pages}
          </span>
          <button
            type="button"
            className={outlineBtn}
            disabled={!pagination.has_next || list.isFetching}
            onClick={() => setPage((current) => current + 1)}
          >
            Next
          </button>
        </nav>
      ) : null}
    </>
  );
}

// ─── Assign dialog (team leads / admins) ──────────────────────────────────────

function AssignDialog({
  masterclass,
  onClose,
  onForbidden,
  onAssigned,
}: {
  masterclass: MasterclassApi | null;
  onClose: () => void;
  onForbidden: () => void;
  onAssigned: (message: string) => void;
}) {
  return (
    <Dialog.Root open={masterclass !== null} onOpenChange={(open) => (open ? undefined : onClose())}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-[120] bg-[var(--fb-v2-overlay)]" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-[121] flex max-h-[85vh] w-[min(calc(100%-2rem),480px)] -translate-x-1/2 -translate-y-1/2 flex-col gap-4 overflow-hidden rounded-xl border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface)] p-5 text-[var(--fb-v2-text)] shadow-xl">
          {masterclass ? (
            <AssignForm
              key={masterclass.notion_id}
              masterclass={masterclass}
              onClose={onClose}
              onForbidden={onForbidden}
              onAssigned={onAssigned}
            />
          ) : null}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function AssignForm({
  masterclass,
  onClose,
  onForbidden,
  onAssigned,
}: {
  masterclass: MasterclassApi;
  onClose: () => void;
  onForbidden: () => void;
  onAssigned: (message: string) => void;
}) {
  const queryClient = useQueryClient();
  const [searchText, setSearchText] = useState("");
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());
  const [dueDate, setDueDate] = useState("");
  const [error, setError] = useState<string | null>(null);
  const directoryQuery = { role: "intern" as const, search: searchText.trim(), page_size: 50 };
  const interns = useQuery({
    queryKey: usersKeys.directory(directoryQuery),
    queryFn: () => fetchUserDirectory(directoryQuery),
  });

  const assign = useMutation({
    mutationFn: () =>
      assignMasterclass(masterclass.notion_id, { user_ids: [...selected], due_date: dueDate || null }),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: masterclassKeys.all });
      const total = result.created + result.updated;
      onAssigned(`Assigned ${masterclass.name || "the masterclass"} to ${total} ${total === 1 ? "person" : "people"}.`);
    },
    onError: (err) => {
      if (apiErrorStatus(err) === 403) {
        onForbidden();
        return;
      }
      setError(apiErrorMessage(err, "Couldn't assign the masterclass."));
    },
  });

  const today = new Date().toISOString().slice(0, 10);
  const tooMany = selected.size > MAX_ASSIGNEES;

  function toggle(id: string) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <form
      className="flex min-h-0 flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        setError(null);
        if (selected.size === 0) {
          setError("Pick at least one intern.");
          return;
        }
        if (tooMany) return;
        assign.mutate();
      }}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <Dialog.Title className="text-base font-semibold text-[var(--fb-v2-heading)]">Assign masterclass</Dialog.Title>
          <Dialog.Description className="mt-1 text-[13px] text-[var(--fb-v2-text-muted)]">
            {masterclass.name || "Untitled masterclass"}
          </Dialog.Description>
        </div>
        <Dialog.Close className="rounded-md p-1 text-[var(--fb-v2-text-muted)] hover:bg-[var(--fb-v2-surface-raised)]" aria-label="Close">
          <X size={16} aria-hidden="true" />
        </Dialog.Close>
      </div>

      <input
        aria-label="Search interns"
        placeholder="Search interns"
        maxLength={100}
        value={searchText}
        onChange={(event) => setSearchText(event.target.value)}
        className={fieldClass}
      />

      <fieldset className="min-h-[120px] flex-1 overflow-y-auto rounded-[5px] border border-[var(--fb-v2-border)] p-2">
        <legend className="sr-only">Interns</legend>
        {interns.isPending ? (
          <p className="p-2 text-[13px] text-[var(--fb-v2-text-muted)]">Loading interns…</p>
        ) : interns.isError ? (
          <p role="alert" className="p-2 text-[13px] text-[var(--fb-v2-error)]">
            {apiErrorMessage(interns.error, "Couldn't load interns.")}
          </p>
        ) : interns.data.results.length === 0 ? (
          <p className="p-2 text-[13px] text-[var(--fb-v2-text-muted)]">No interns found.</p>
        ) : (
          interns.data.results.map((person) => (
            <label
              key={person.id}
              className="flex cursor-pointer items-center gap-2 rounded-[5px] px-2 py-1.5 text-[13px] hover:bg-[var(--fb-v2-surface-raised)]"
            >
              <input
                type="checkbox"
                aria-label={person.name}
                checked={selected.has(person.id)}
                onChange={() => toggle(person.id)}
              />
              <span className="font-medium text-[var(--fb-v2-heading)]">{person.name}</span>
              <span className="truncate text-[var(--fb-v2-text-muted)]">
                {person.teams.map((team) => team.name).join(", ")}
              </span>
            </label>
          ))
        )}
      </fieldset>

      <label className="flex flex-col gap-1 text-[13px] text-[var(--fb-v2-text-muted)]">
        Due date (optional)
        <input type="date" min={today} value={dueDate} onChange={(event) => setDueDate(event.target.value)} className={fieldClass} />
      </label>

      {tooMany ? (
        <p role="alert" className="text-[13px] text-[var(--fb-v2-error)]">
          You can assign at most {MAX_ASSIGNEES} people at once.
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="text-[13px] text-[var(--fb-v2-error)]">
          {error}
        </p>
      ) : null}

      <div className="flex justify-end gap-2">
        <button type="button" className={outlineBtn} onClick={onClose}>
          Cancel
        </button>
        <button type="submit" className={primaryBtn} disabled={assign.isPending || tooMany}>
          {assign.isPending ? "Assigning…" : `Assign${selected.size ? ` (${selected.size})` : ""}`}
        </button>
      </div>
    </form>
  );
}

// ─── Shared bits ──────────────────────────────────────────────────────────────

function NotionLink({ url }: { url: string }) {
  const href = safeHttpUrl(url);
  if (!href) return <span className="text-[var(--fb-v2-text-muted)]">Link unavailable</span>;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1 font-medium text-[var(--fb-masterclass-notion-link)] hover:underline"
    >
      Open in Notion
      <ArrowUpRight size={14} strokeWidth={2} aria-hidden="true" />
    </a>
  );
}

function TableShell({
  caption,
  busy,
  headers,
  children,
}: {
  caption: string;
  busy: boolean;
  headers: string[];
  children: ReactNode;
}) {
  return (
    <div
      className="overflow-x-auto rounded-[22px] border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface)]"
      aria-busy={busy}
    >
      <table className="w-full border-collapse text-left text-[13px]">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-[var(--fb-v2-surface-raised)] text-[13px] font-medium uppercase tracking-wide text-[var(--fb-v2-text-muted)]">
          <tr>
            {headers.map((header) => (
              <th key={header} scope="col" className="px-4 py-3 font-medium">
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--fb-v2-divider)]">{children}</tbody>
      </table>
    </div>
  );
}

function SkeletonRow({ width, cells }: { width: string; cells: number }) {
  return (
    <tr className="h-14">
      {Array.from({ length: cells }, (_, index) => (
        <td key={index} className="px-4">
          <div className={`h-2 animate-pulse rounded-full bg-[var(--fb-v2-border)] ${index === 0 ? width : "w-[72px]"}`} />
        </td>
      ))}
    </tr>
  );
}

function StateCard({
  icon,
  title,
  description,
  role,
  action,
}: {
  icon: ReactNode;
  title: string;
  description: string;
  role?: "alert";
  action?: ReactNode;
}) {
  return (
    <div
      role={role}
      className="flex min-h-[340px] flex-1 flex-col items-center justify-center gap-1 rounded-xl border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface-raised)] px-6 py-10 text-center"
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-[var(--fb-v2-accent-subtle)] text-[var(--fb-masterclass-notion-link)]">
        {icon}
      </div>
      <h2 className="text-sm font-semibold text-[var(--fb-v2-heading)]">{title}</h2>
      <p className="max-w-[420px] text-[12px] leading-relaxed text-[var(--fb-v2-text-muted)]">{description}</p>
      {action ? <div className="mt-3">{action}</div> : null}
    </div>
  );
}
