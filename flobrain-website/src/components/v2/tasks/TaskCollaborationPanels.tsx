"use client";

import { Download, Trash2 } from "lucide-react";
import { useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient, type QueryKey } from "@tanstack/react-query";

import { apiErrorMessage } from "@/lib/api/common";
import {
  TASK_COMMENT_KIND_LABELS,
  TASK_COMMENT_MAX,
  TASK_FILE_ACCEPT,
  TASK_IDEA_MAX,
  TASK_MAX_FILES,
  TASK_RESOURCE_NOTES_MAX,
  TASK_RESOURCE_TITLE_MAX,
  TASK_RESOURCE_URL_MAX,
  TASK_UPDATE_TEXT_MAX,
  createTaskComment,
  createTaskIdea,
  createTaskResource,
  createTaskUpdate,
  deleteTaskComment,
  deleteTaskIdea,
  deleteTaskResource,
  deleteTaskUpdate,
  downloadTaskUpdateFile,
  fetchTaskComments,
  fetchTaskIdeas,
  fetchTaskResources,
  fetchTaskUpdates,
  formatBytes,
  isHttpUrl,
  safeHref,
  tasksKeys,
  validateTaskFiles,
  type TaskCommentKind,
} from "@/lib/api/tasks";
import { formatTaskMoment } from "./useTaskHelpers";

import "./TaskViews.css";
import "./CreateTaskForm.css";

type PanelsProps = {
  taskId: number;
  /** Signed-in user id; used to show delete on the user's own items. */
  currentUserId?: string;
  /** The viewer created the task, so may remove anyone's resources, updates and ideas. */
  isTaskCreator?: boolean;
  /** The viewer leads the task's team; same removal rights as the creator. */
  isTeamLead?: boolean;
};

function Panel({
  title,
  hint,
  children,
}: {
  title: string;
  hint: string | null;
  children: (open: boolean) => ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const regionId = useId();
  return (
    <div className="fb-v2-task-detail-panel" data-open={open ? "true" : undefined}>
      <button
        type="button"
        className="fb-v2-task-detail-panel-toggle"
        aria-expanded={open}
        aria-controls={regionId}
        aria-label={hint ? `${title} ${hint}` : title}
        onClick={() => setOpen((previous) => !previous)}
      >
        <span className="fb-v2-task-detail-panel-label">
          <span className="fb-v2-task-detail-panel-title">{title}</span>
          {hint ? <span className="fb-v2-task-detail-panel-hint"> {hint}</span> : null}
        </span>
        <span className="fb-v2-task-detail-panel-add" aria-hidden="true">
          {open ? "−" : "+"}
        </span>
      </button>
      <div
        id={regionId}
        className="fb-v2-task-detail-panel-body"
        role="region"
        aria-label={title}
        hidden={!open}
      >
        {open ? children(open) : null}
      </div>
    </div>
  );
}

function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <label className="fb-v2-task-detail-panel-field" htmlFor={id}>
      <span className="fb-v2-task-detail-panel-field-label">{label}</span>
      {children}
    </label>
  );
}

function ListState({ loading, error, empty }: { loading: boolean; error: unknown; empty: boolean }) {
  if (loading) return <p className="fb-v2-collab-muted" role="status">Loading…</p>;
  if (error) {
    return (
      <p className="fb-v2-collab-error" role="alert">
        {apiErrorMessage(error, "This section could not be loaded.")}
      </p>
    );
  }
  if (empty) return <p className="fb-v2-collab-muted">Nothing here yet.</p>;
  return null;
}

function DeleteButton({ label, onClick, disabled }: { label: string; onClick: () => void; disabled?: boolean }) {
  return (
    <button type="button" className="fb-v2-board-icon-btn" aria-label={label} onClick={onClick} disabled={disabled}>
      <Trash2 size={14} aria-hidden="true" />
    </button>
  );
}

/** Create + delete mutations that refresh one list and report errors in the panel. */
function useListMutations<TInput>(
  key: QueryKey,
  create: (input: TInput) => Promise<unknown>,
  remove: (itemId: number) => Promise<void>,
  onCreated: () => void
) {
  const queryClient = useQueryClient();
  const [error, setError] = useState("");
  const refresh = () => void queryClient.invalidateQueries({ queryKey: key });
  const createMutation = useMutation({
    mutationFn: create,
    onSuccess: () => {
      setError("");
      onCreated();
      refresh();
    },
    onError: (err) => setError(apiErrorMessage(err, "This could not be saved.")),
  });
  const removeMutation = useMutation({
    mutationFn: remove,
    onSuccess: () => {
      setError("");
      refresh();
    },
    onError: (err) => setError(apiErrorMessage(err, "This could not be removed.")),
  });
  return { createMutation, removeMutation, error, setError };
}

// ─── Progress updates ─────────────────────────────────────────────────────────

function ProgressUpdatesBody({ taskId, currentUserId, isTaskCreator, isTeamLead }: PanelsProps) {
  const canModerate = Boolean(isTaskCreator || isTeamLead);
  const fileInput = useRef<HTMLInputElement>(null);
  const [progress, setProgress] = useState("");
  const [nextSteps, setNextSteps] = useState("");
  const [percent, setPercent] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [downloadError, setDownloadError] = useState("");
  const key = tasksKeys.updates(taskId);
  const updates = useQuery({ queryKey: key, queryFn: () => fetchTaskUpdates(taskId) });
  const { createMutation, removeMutation, error, setError } = useListMutations(
    key,
    (input: Parameters<typeof createTaskUpdate>[1]) => createTaskUpdate(taskId, input),
    (updateId) => deleteTaskUpdate(taskId, updateId),
    () => {
      setProgress("");
      setNextSteps("");
      setPercent("");
      setFiles([]);
      if (fileInput.current) fileInput.current.value = "";
    }
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = progress.trim();
    if (!text) return setError("Describe the progress you made.");
    if (text.length > TASK_UPDATE_TEXT_MAX || nextSteps.trim().length > TASK_UPDATE_TEXT_MAX) {
      return setError(`Progress and next steps can be at most ${TASK_UPDATE_TEXT_MAX} characters.`);
    }
    let percentValue: number | null = null;
    if (percent.trim()) {
      percentValue = Number(percent);
      if (!Number.isInteger(percentValue) || percentValue < 0 || percentValue > 100) {
        return setError("Percent complete must be a whole number from 0 to 100.");
      }
    }
    const fileError = validateTaskFiles(files);
    if (fileError) return setError(fileError);
    createMutation.mutate({ progress: text, next_steps: nextSteps.trim(), percent_complete: percentValue, files });
  }

  const list = updates.data ?? [];
  return (
    <>
      <ListState loading={updates.isLoading} error={updates.error} empty={list.length === 0} />
      <ul className="fb-v2-collab-list">
        {list.map((update) => (
          <li key={update.id} className="fb-v2-collab-item">
            <div className="fb-v2-collab-item-head">
              <span className="fb-v2-collab-author">{update.author.name}</span>
              <span className="fb-v2-collab-muted">
                {formatTaskMoment(update.created_at)}
                {update.percent_complete !== null ? ` · ${update.percent_complete}% complete` : ""}
              </span>
              {update.author.id === currentUserId || canModerate ? (
                <DeleteButton
                  label="Delete update"
                  disabled={removeMutation.isPending}
                  onClick={() => removeMutation.mutate(update.id)}
                />
              ) : null}
            </div>
            <p className="fb-v2-collab-text">{update.progress}</p>
            {update.next_steps ? (
              <p className="fb-v2-collab-text">
                <span className="fb-v2-collab-muted">Next: </span>
                {update.next_steps}
              </p>
            ) : null}
            {update.files.length > 0 ? (
              <ul className="fb-v2-collab-files">
                {update.files.map((file) => (
                  <li key={file.id}>
                    <button
                      type="button"
                      className="fb-v2-collab-file"
                      onClick={() => {
                        setDownloadError("");
                        downloadTaskUpdateFile(taskId, update.id, file).catch((err: unknown) =>
                          setDownloadError(apiErrorMessage(err, "The file could not be downloaded."))
                        );
                      }}
                    >
                      <Download size={12} aria-hidden="true" />
                      {file.name} ({formatBytes(file.size)})
                    </button>
                  </li>
                ))}
              </ul>
            ) : null}
          </li>
        ))}
      </ul>
      {downloadError ? <p className="fb-v2-collab-error" role="alert">{downloadError}</p> : null}

      <form className="fb-v2-collab-form" onSubmit={handleSubmit} noValidate>
        <Field id={`update-progress-${taskId}`} label="Progress">
          <textarea
            id={`update-progress-${taskId}`}
            className="fb-v2-task-input fb-v2-task-textarea"
            rows={3}
            maxLength={TASK_UPDATE_TEXT_MAX}
            placeholder="What moved forward?"
            value={progress}
            onChange={(event) => setProgress(event.target.value)}
          />
        </Field>
        <Field id={`update-next-${taskId}`} label="Next steps">
          <textarea
            id={`update-next-${taskId}`}
            className="fb-v2-task-input fb-v2-task-textarea"
            rows={2}
            maxLength={TASK_UPDATE_TEXT_MAX}
            placeholder="What comes next?"
            value={nextSteps}
            onChange={(event) => setNextSteps(event.target.value)}
          />
        </Field>
        <Field id={`update-percent-${taskId}`} label="Percent complete">
          <input
            id={`update-percent-${taskId}`}
            className="fb-v2-task-input"
            type="number"
            min={0}
            max={100}
            step={1}
            value={percent}
            onChange={(event) => setPercent(event.target.value)}
          />
        </Field>
        <Field id={`update-files-${taskId}`} label={`Files (up to ${TASK_MAX_FILES}, 10 MB each)`}>
          <input
            id={`update-files-${taskId}`}
            ref={fileInput}
            className="fb-v2-task-input"
            type="file"
            multiple
            accept={TASK_FILE_ACCEPT}
            onChange={(event) => setFiles(Array.from(event.target.files ?? []))}
          />
        </Field>
        {error ? <p className="fb-v2-collab-error" role="alert">{error}</p> : null}
        <button type="submit" className="fb-v2-board-btn" disabled={createMutation.isPending}>
          {createMutation.isPending ? "Posting…" : "Post update"}
        </button>
      </form>
    </>
  );
}

// ─── Comments ─────────────────────────────────────────────────────────────────

const COMMENT_KINDS: readonly TaskCommentKind[] = ["feedback", "question", "blocker", "general"];

function CommentsBody({ taskId, currentUserId }: PanelsProps) {
  const [body, setBody] = useState("");
  const [kind, setKind] = useState<TaskCommentKind>("feedback");
  const key = tasksKeys.comments(taskId);
  const comments = useQuery({ queryKey: key, queryFn: () => fetchTaskComments(taskId) });
  const { createMutation, removeMutation, error, setError } = useListMutations(
    key,
    (input: { body: string; kind: TaskCommentKind }) => createTaskComment(taskId, input),
    (commentId) => deleteTaskComment(taskId, commentId),
    () => setBody("")
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = body.trim();
    if (!text) return setError("Write a comment first.");
    if (text.length > TASK_COMMENT_MAX) return setError(`Comments can be at most ${TASK_COMMENT_MAX} characters.`);
    createMutation.mutate({ body: text, kind });
  }

  const list = comments.data ?? [];
  return (
    <>
      <ListState loading={comments.isLoading} error={comments.error} empty={list.length === 0} />
      <ul className="fb-v2-collab-list">
        {list.map((comment) => (
          <li key={comment.id} className="fb-v2-collab-item">
            <div className="fb-v2-collab-item-head">
              <span className="fb-v2-collab-author">{comment.author_name}</span>
              <span className="fb-v2-collab-tag" data-kind={comment.kind}>
                {TASK_COMMENT_KIND_LABELS[comment.kind]}
              </span>
              <span className="fb-v2-collab-muted">{formatTaskMoment(comment.created_at)}</span>
              {comment.author === currentUserId ? (
                <DeleteButton
                  label="Delete comment"
                  disabled={removeMutation.isPending}
                  onClick={() => removeMutation.mutate(comment.id)}
                />
              ) : null}
            </div>
            <p className="fb-v2-collab-text">{comment.body}</p>
          </li>
        ))}
      </ul>

      <form className="fb-v2-collab-form" onSubmit={handleSubmit} noValidate>
        <Field id={`comment-kind-${taskId}`} label="Type">
          <select
            id={`comment-kind-${taskId}`}
            className="fb-v2-task-input"
            value={kind}
            onChange={(event) => setKind(event.target.value as TaskCommentKind)}
          >
            {COMMENT_KINDS.map((option) => (
              <option key={option} value={option}>
                {TASK_COMMENT_KIND_LABELS[option]}
              </option>
            ))}
          </select>
        </Field>
        <Field id={`comment-body-${taskId}`} label="Comment">
          <textarea
            id={`comment-body-${taskId}`}
            className="fb-v2-task-input fb-v2-task-textarea"
            rows={3}
            maxLength={TASK_COMMENT_MAX}
            placeholder="Share feedback, ask a question or call out a blocker"
            value={body}
            onChange={(event) => setBody(event.target.value)}
          />
        </Field>
        {error ? <p className="fb-v2-collab-error" role="alert">{error}</p> : null}
        <button type="submit" className="fb-v2-board-btn" disabled={createMutation.isPending}>
          {createMutation.isPending ? "Posting…" : "Post comment"}
        </button>
      </form>
    </>
  );
}

// ─── Resources ────────────────────────────────────────────────────────────────

function ResourcesBody({ taskId, currentUserId, isTaskCreator, isTeamLead }: PanelsProps) {
  const canModerate = Boolean(isTaskCreator || isTeamLead);
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [notes, setNotes] = useState("");
  const key = tasksKeys.resources(taskId);
  const resources = useQuery({ queryKey: key, queryFn: () => fetchTaskResources(taskId) });
  const { createMutation, removeMutation, error, setError } = useListMutations(
    key,
    (input: { title: string; url: string; notes: string }) => createTaskResource(taskId, input),
    (resourceId) => deleteTaskResource(taskId, resourceId),
    () => {
      setTitle("");
      setUrl("");
      setNotes("");
    }
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanTitle = title.trim();
    const cleanUrl = url.trim();
    if (!cleanTitle) return setError("Give the resource a title.");
    if (cleanTitle.length > TASK_RESOURCE_TITLE_MAX) {
      return setError(`Titles can be at most ${TASK_RESOURCE_TITLE_MAX} characters.`);
    }
    if (!isHttpUrl(cleanUrl) || cleanUrl.length > TASK_RESOURCE_URL_MAX) {
      return setError("Enter a full http:// or https:// link.");
    }
    if (notes.trim().length > TASK_RESOURCE_NOTES_MAX) {
      return setError(`Notes can be at most ${TASK_RESOURCE_NOTES_MAX} characters.`);
    }
    createMutation.mutate({ title: cleanTitle, url: cleanUrl, notes: notes.trim() });
  }

  const list = resources.data ?? [];
  return (
    <>
      <ListState loading={resources.isLoading} error={resources.error} empty={list.length === 0} />
      <ul className="fb-v2-collab-list">
        {list.map((resource) => {
          const href = safeHref(resource.url);
          return (
            <li key={resource.id} className="fb-v2-collab-item">
              <div className="fb-v2-collab-item-head">
                {href ? (
                  <a className="fb-v2-collab-link" href={href} target="_blank" rel="noopener noreferrer">
                    {resource.title}
                  </a>
                ) : (
                  <span className="fb-v2-collab-author">{resource.title}</span>
                )}
                <span className="fb-v2-collab-muted">
                  {resource.created_by ? `${resource.created_by.name} · ` : ""}
                  {formatTaskMoment(resource.created_at)}
                </span>
                {resource.created_by?.id === currentUserId || canModerate ? (
                  <DeleteButton
                    label={`Remove ${resource.title}`}
                    disabled={removeMutation.isPending}
                    onClick={() => removeMutation.mutate(resource.id)}
                  />
                ) : null}
              </div>
              {resource.notes ? <p className="fb-v2-collab-text">{resource.notes}</p> : null}
            </li>
          );
        })}
      </ul>

      <form className="fb-v2-collab-form" onSubmit={handleSubmit} noValidate>
        <Field id={`resource-title-${taskId}`} label="Resource title">
          <input
            id={`resource-title-${taskId}`}
            className="fb-v2-task-input"
            maxLength={TASK_RESOURCE_TITLE_MAX}
            placeholder="Doc, spec, report, or design name"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        </Field>
        <Field id={`resource-url-${taskId}`} label="Link">
          <input
            id={`resource-url-${taskId}`}
            className="fb-v2-task-input"
            type="url"
            inputMode="url"
            maxLength={TASK_RESOURCE_URL_MAX}
            placeholder="https://"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
          />
        </Field>
        <Field id={`resource-notes-${taskId}`} label="Notes">
          <textarea
            id={`resource-notes-${taskId}`}
            className="fb-v2-task-input fb-v2-task-textarea"
            rows={2}
            maxLength={TASK_RESOURCE_NOTES_MAX}
            placeholder="Why this resource matters"
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
          />
        </Field>
        {error ? <p className="fb-v2-collab-error" role="alert">{error}</p> : null}
        <button type="submit" className="fb-v2-board-btn" disabled={createMutation.isPending}>
          {createMutation.isPending ? "Adding…" : "Add resource"}
        </button>
      </form>
    </>
  );
}

// ─── Brainwriting ─────────────────────────────────────────────────────────────

function IdeasBody({ taskId, currentUserId, isTaskCreator, isTeamLead }: PanelsProps) {
  const canModerate = Boolean(isTaskCreator || isTeamLead);
  const [body, setBody] = useState("");
  const key = tasksKeys.ideas(taskId);
  const ideas = useQuery({ queryKey: key, queryFn: () => fetchTaskIdeas(taskId) });
  const { createMutation, removeMutation, error, setError } = useListMutations(
    key,
    (text: string) => createTaskIdea(taskId, text),
    (ideaId) => deleteTaskIdea(taskId, ideaId),
    () => setBody("")
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = body.trim();
    if (!text) return setError("Write an idea first.");
    if (text.length > TASK_IDEA_MAX) return setError(`Ideas can be at most ${TASK_IDEA_MAX} characters.`);
    createMutation.mutate(text);
  }

  const list = ideas.data ?? [];
  return (
    <>
      <ListState loading={ideas.isLoading} error={ideas.error} empty={list.length === 0} />
      <ul className="fb-v2-collab-list">
        {list.map((idea) => (
          <li key={idea.id} className="fb-v2-collab-item">
            <div className="fb-v2-collab-item-head">
              <span className="fb-v2-collab-author">{idea.author.name}</span>
              <span className="fb-v2-collab-muted">{formatTaskMoment(idea.created_at)}</span>
              {idea.author.id === currentUserId || canModerate ? (
                <DeleteButton
                  label="Delete idea"
                  disabled={removeMutation.isPending}
                  onClick={() => removeMutation.mutate(idea.id)}
                />
              ) : null}
            </div>
            <p className="fb-v2-collab-text">{idea.body}</p>
          </li>
        ))}
      </ul>

      <form className="fb-v2-collab-form" onSubmit={handleSubmit} noValidate>
        <Field id={`idea-body-${taskId}`} label="Idea">
          <textarea
            id={`idea-body-${taskId}`}
            className="fb-v2-task-input fb-v2-task-textarea"
            rows={3}
            maxLength={TASK_IDEA_MAX}
            placeholder="Capture an idea for the team"
            value={body}
            onChange={(event) => setBody(event.target.value)}
          />
        </Field>
        {error ? <p className="fb-v2-collab-error" role="alert">{error}</p> : null}
        <button type="submit" className="fb-v2-board-btn" disabled={createMutation.isPending}>
          {createMutation.isPending ? "Adding…" : "Add idea"}
        </button>
      </form>
    </>
  );
}

/**
 * Collaboration panels on the task detail pages. Each panel loads its list when opened.
 * Everything users typed is rendered as plain text.
 */
export function TaskCollaborationPanels(props: PanelsProps) {
  return (
    <div className="fb-v2-task-detail-panels">
      <Panel title="Progress Updates / WIP" hint="(files, progress, next steps)">
        {() => <ProgressUpdatesBody {...props} />}
      </Panel>
      <Panel title="Team/Task Comments" hint="(feedback, questions, blockers)">
        {() => <CommentsBody {...props} />}
      </Panel>
      <Panel title="Related Resources" hint="(docs, specs, reports, designs)">
        {() => <ResourcesBody {...props} />}
      </Panel>
      <Panel title="Brainwriting" hint={null}>
        {() => <IdeasBody {...props} />}
      </Panel>
    </div>
  );
}
