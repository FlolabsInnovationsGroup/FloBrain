import { beforeEach, describe, expect, it, vi } from "vitest";

const { get, post, put, patch, del } = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
  patch: vi.fn(),
  del: vi.fn(),
}));
vi.mock("@/lib/axios", () => ({ apiClient: { get, post, put, patch, delete: del } }));

const { downloadFile } = vi.hoisted(() => ({ downloadFile: vi.fn() }));
vi.mock("./common", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./common")>()),
  downloadFile,
}));

import {
  TASK_FILE_MAX_BYTES,
  assignTask,
  createBoardTask,
  createTaskComment,
  createTaskResource,
  createTaskUpdate,
  deleteBoardTask,
  deleteTaskIdea,
  downloadSubmissionFile,
  downloadTaskUpdateFile,
  fetchTaskBoard,
  fetchTaskComments,
  fetchTaskReport,
  isHttpUrl,
  moveTaskInBoard,
  normalizeDeliverableUrl,
  parseTaskId,
  removeTaskFromBoard,
  reviewTaskSubmission,
  safeHref,
  saveTaskSubmissionDraft,
  submitTaskSubmission,
  toUiTask,
  unassignTask,
  updateBoardTask,
  updateTask,
  validateTaskFiles,
} from "./tasks";
import { assignmentTask, boardTask, emptyBoard } from "@/components/v2/tasks/taskFixtures";

function file(name: string, size = 10): File {
  const value = new File(["x"], name);
  Object.defineProperty(value, "size", { value: size });
  return value;
}

beforeEach(() => {
  for (const fn of [get, post, put, patch, del, downloadFile]) fn.mockReset();
  for (const fn of [get, post, put, patch, del]) fn.mockResolvedValue({ data: {} });
});

describe("tasks API paths", () => {
  it("uses the personal and team board endpoints", async () => {
    await fetchTaskBoard({ kind: "personal" });
    expect(get).toHaveBeenCalledWith("/api/tasks/personal/");
    await fetchTaskBoard({ kind: "team", teamId: 7 });
    expect(get).toHaveBeenCalledWith("/api/tasks/teams/7/");

    await createBoardTask({ kind: "team", teamId: 7 }, { title: "A" });
    expect(post).toHaveBeenCalledWith("/api/tasks/teams/7/tasks/", { title: "A" });
    await updateBoardTask({ kind: "personal" }, 3, { status: "done" });
    expect(patch).toHaveBeenCalledWith("/api/tasks/personal/tasks/3/", { status: "done" });
    await deleteBoardTask({ kind: "team", teamId: 7 }, 3);
    expect(del).toHaveBeenCalledWith("/api/tasks/teams/7/tasks/3/");
  });

  it("patches, assigns and unassigns a task by id", async () => {
    await updateTask(4, { status: "completed" });
    expect(patch).toHaveBeenCalledWith("/api/tasks/4/", { status: "completed" });
    await assignTask(4, "user-1");
    expect(post).toHaveBeenCalledWith("/api/tasks/4/assign/", { user_id: "user-1" });
    await unassignTask(4);
    expect(del).toHaveBeenCalledWith("/api/tasks/4/assign/");
  });

  it("rejects ids that are not positive integers before calling the API", async () => {
    await expect(updateTask(Number.NaN, {})).rejects.toThrow("Invalid id.");
    await expect(deleteTaskIdea(1, -2)).rejects.toThrow("Invalid id.");
    expect(patch).not.toHaveBeenCalled();
    expect(del).not.toHaveBeenCalled();
  });

  it("filters comments by kind and posts comment and resource bodies", async () => {
    await fetchTaskComments(2, "blocker");
    expect(get).toHaveBeenCalledWith("/api/tasks/2/comments/", { params: { kind: "blocker" } });
    await createTaskComment(2, { body: "Hi", kind: "question" });
    expect(post).toHaveBeenCalledWith("/api/tasks/2/comments/", { body: "Hi", kind: "question" });
    await createTaskResource(2, { title: "Spec", url: "https://x.dev" });
    expect(post).toHaveBeenCalledWith("/api/tasks/2/resources/", { title: "Spec", url: "https://x.dev" });
  });

  it("sends progress updates as multipart with files and skips empty fields", async () => {
    const pdf = file("a.pdf");
    await createTaskUpdate(2, { progress: "Did it", next_steps: "", percent_complete: 40, files: [pdf] });
    const [path, form] = post.mock.calls[0] as [string, FormData];
    expect(path).toBe("/api/tasks/2/updates/");
    expect(form.get("progress")).toBe("Did it");
    expect(form.get("percent_complete")).toBe("40");
    expect(form.has("next_steps")).toBe(false);
    expect(form.getAll("files")).toHaveLength(1);
  });

  it("submits, saves drafts and reviews submissions", async () => {
    await submitTaskSubmission(3, { deliverable_url: "https://a.io", note: "n", files: [] });
    const [path, form] = post.mock.calls[0] as [string, FormData];
    expect(path).toBe("/api/tasks/3/submission/");
    expect(form.get("deliverable_url")).toBe("https://a.io");
    expect(form.get("note")).toBe("n");

    await saveTaskSubmissionDraft(3, { note: "draft" });
    expect(put.mock.calls[0][0]).toBe("/api/tasks/3/submission/draft/");

    await reviewTaskSubmission(3, { decision: "changes_requested", message: "m", requested_changes: ["x"] });
    expect(post).toHaveBeenLastCalledWith("/api/tasks/3/submission/review/", {
      decision: "changes_requested",
      message: "m",
      requested_changes: ["x"],
    });
  });

  it("builds download paths from ids", async () => {
    await downloadTaskUpdateFile(1, 2, { id: 3, name: "a.pdf" });
    expect(downloadFile).toHaveBeenCalledWith("/api/tasks/1/updates/2/files/3/", "a.pdf");
    await downloadSubmissionFile(1, { id: 9, name: "b.png" });
    expect(downloadFile).toHaveBeenCalledWith("/api/tasks/1/submission/files/9/", "b.png");
  });

  it("passes report scope and team filters", async () => {
    await fetchTaskReport({ scope: "team", team_id: 7 });
    expect(get).toHaveBeenCalledWith("/api/reports/tasks/", { params: { scope: "team", team_id: 7 } });
  });
});

describe("tasks helpers", () => {
  it("maps API tasks to the UI task shape", () => {
    const ui = toUiTask(assignmentTask({ priority: "urgent", due_date: null }));
    expect(ui).toMatchObject({
      id: "1",
      status: "active",
      priority: "urgent",
      dueDate: "",
      team: { id: "7", name: "UX/UI Design" },
      project: { id: "2", name: "FloHealth" },
      sections: { objective: "Ship a clearer structure", acceptanceCriteria: ["Mobile layouts included"] },
    });
    const personal = toUiTask(assignmentTask({ team_info: null, project_info: null, sections: {} }));
    expect(personal.team).toEqual({ id: "personal", name: "Personal" });
    expect(personal.project).toEqual({ id: "none", name: "No project" });
    expect(personal.sections.steps).toEqual([]);
  });

  it("moves and removes tasks between board columns without mutating the input", () => {
    const board = emptyBoard({
      tasks: { ...emptyBoard().tasks, todo: [boardTask({ id: 1, status: "todo" })] },
    });
    const moved = moveTaskInBoard(board, 1, "done");
    expect(moved.tasks.todo).toHaveLength(0);
    expect(moved.tasks.done[0]).toMatchObject({ id: 1, status: "done" });
    expect(board.tasks.todo).toHaveLength(1);
    expect(moveTaskInBoard(board, 99, "done")).toBe(board);
    expect(removeTaskFromBoard(board, 1).tasks.todo).toHaveLength(0);
  });

  it("validates files against the backend limits", () => {
    expect(validateTaskFiles([file("a.pdf")])).toBeNull();
    expect(validateTaskFiles([file("a.exe")])).toMatch(/file type not allowed/);
    expect(validateTaskFiles([file("a.pdf", 0)])).toMatch(/empty/);
    expect(validateTaskFiles([file("a.pdf", TASK_FILE_MAX_BYTES + 1)])).toMatch(/larger than 10 MB/);
    expect(validateTaskFiles(Array.from({ length: 6 }, (_, i) => file(`${i}.png`)))).toMatch(/at most 5/);
  });

  it("only allows http(s) links", () => {
    expect(isHttpUrl("https://example.com")).toBe(true);
    expect(isHttpUrl("javascript:alert(1)")).toBe(false);
    expect(safeHref("data:text/html,x")).toBeNull();
    expect(safeHref(" http://a.io/x ")).toBe("http://a.io/x");
    expect(normalizeDeliverableUrl("notion.so/page")).toBe("https://notion.so/page");
    expect(normalizeDeliverableUrl("javascript:alert(1)")).toBe("");
    expect(normalizeDeliverableUrl("ftp://a.io")).toBe("");
  });

  it("parses route task ids", () => {
    expect(parseTaskId("12")).toBe(12);
    expect(parseTaskId("0")).toBeNull();
    expect(parseTaskId("task-1")).toBeNull();
    expect(parseTaskId("1e3")).toBeNull();
  });
});
