import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { renderWithProviders } from "@/test/render";
import { toUiTask } from "@/lib/api/tasks";
import { TaskDetailsScreen } from "./TaskDetailsScreen";
import { INTERN, LEAD, detailTask, submissionState, version } from "./taskFixtures";

const api = vi.hoisted(() => ({
  fetchTaskSubmission: vi.fn(),
  reviewTaskSubmission: vi.fn(),
  updateTask: vi.fn(),
  assignTask: vi.fn(),
  unassignTask: vi.fn(),
  fetchTaskComments: vi.fn(),
  createTaskComment: vi.fn(),
  deleteTaskComment: vi.fn(),
  fetchTaskResources: vi.fn(),
  createTaskResource: vi.fn(),
  fetchTaskUpdates: vi.fn(),
  fetchTaskIdeas: vi.fn(),
}));
vi.mock("@/lib/api/tasks", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/tasks")>()),
  ...api,
}));
vi.mock("@/lib/api/users", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/users")>()),
  fetchUserDirectory: vi.fn().mockResolvedValue({ results: [], pagination: {} }),
}));

const task = toUiTask(detailTask());

function renderScreen(currentUserId = LEAD.id) {
  return renderWithProviders(<TaskDetailsScreen task={task} taskId={1} currentUserId={currentUserId} />);
}

beforeEach(() => {
  for (const fn of Object.values(api)) fn.mockReset();
  api.fetchTaskSubmission.mockResolvedValue(submissionState({ can_submit: false }));
  api.fetchTaskComments.mockResolvedValue([]);
  api.fetchTaskResources.mockResolvedValue([]);
  api.fetchTaskUpdates.mockResolvedValue([]);
  api.fetchTaskIdeas.mockResolvedValue([]);
});

describe("TaskDetailsScreen", () => {
  it("shows the task fields from the API and a back link", async () => {
    renderScreen();

    expect(screen.getByRole("link", { name: /Back to tasks/i })).toHaveAttribute("href", "/leadership/tasks");
    expect(screen.getByRole("heading", { name: "Update Product Structure" })).toBeInTheDocument();
    expect(screen.getByText(INTERN.name)).toBeInTheDocument();
    expect(screen.getByText("UX/UI Design")).toBeInTheDocument();
    expect(screen.getByText("FloHealth")).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Change status" })).toHaveValue("active");
    expect(await screen.findByText("Nothing has been submitted yet.")).toBeInTheDocument();
    expect(screen.queryByText(/zoom/i)).not.toBeInTheDocument();
  });

  it("expands a detail section", () => {
    renderScreen();
    const toggle = screen.getByRole("button", { name: /Objective/ });
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Ship a clearer structure")).toBeVisible();
  });

  it("changes status and rolls back when the server refuses", async () => {
    api.updateTask.mockRejectedValue(new Error("Nope"));
    renderScreen();
    const select = screen.getByRole("combobox", { name: "Change status" });

    fireEvent.change(select, { target: { value: "completed" } });

    await waitFor(() => expect(api.updateTask).toHaveBeenCalledWith(1, { status: "completed" }));
    expect(await screen.findByText("Nope")).toBeInTheDocument();
    expect(select).toHaveValue("active");
  });

  it("lets a reviewer request changes on the submitted version", async () => {
    api.fetchTaskSubmission.mockResolvedValue(
      submissionState({ workflow_status: "in_review", version: 1, current: version(), can_review: true })
    );
    const reviewed = submissionState({ workflow_status: "changes_requested", version: 1, current: version() });
    api.reviewTaskSubmission.mockResolvedValue(reviewed);
    renderScreen();

    const link = await screen.findByRole("link", { name: /Onboarding flow/ });
    expect(link).toHaveAttribute("href", "https://figma.com/file/abc");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");

    fireEvent.click(screen.getByRole("button", { name: "Request changes" }));
    expect(await screen.findByText(/Say what needs to change/)).toBeInTheDocument();
    expect(api.reviewTaskSubmission).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Requested changes/), { target: { value: "Fix spacing\n\nAdd states" } });
    // The refetch after the review returns the new state too.
    api.fetchTaskSubmission.mockResolvedValue(reviewed);
    fireEvent.click(screen.getByRole("button", { name: "Request changes" }));

    await waitFor(() =>
      expect(api.reviewTaskSubmission).toHaveBeenCalledWith(1, {
        decision: "changes_requested",
        message: "",
        requested_changes: ["Fix spacing", "Add states"],
      })
    );
    expect(await screen.findByText("Changes requested")).toBeInTheDocument();
  });

  it("loads comments when the panel opens, renders them as text and posts new ones", async () => {
    api.fetchTaskComments.mockResolvedValue([
      { id: 3, author: INTERN.id, author_name: INTERN.name, body: "<b>bold?</b>", kind: "blocker", created_at: "2026-12-12T10:00:00Z" },
    ]);
    api.createTaskComment.mockResolvedValue({});
    renderScreen(INTERN.id);

    expect(api.fetchTaskComments).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /Team\/Task Comments/ }));

    const region = screen.getByRole("region", { name: "Team/Task Comments" });
    expect(await within(region).findByText("<b>bold?</b>")).toBeInTheDocument();
    expect(within(region).getByRole("button", { name: "Delete comment" })).toBeInTheDocument();

    fireEvent.change(within(region).getByLabelText("Type"), { target: { value: "question" } });
    fireEvent.change(within(region).getByLabelText("Comment"), { target: { value: "  Is v2 ready?  " } });
    fireEvent.click(within(region).getByRole("button", { name: "Post comment" }));

    await waitFor(() =>
      expect(api.createTaskComment).toHaveBeenCalledWith(1, { body: "Is v2 ready?", kind: "question" })
    );
  });

  it("only accepts and renders http(s) resource links", async () => {
    api.fetchTaskResources.mockResolvedValue([
      { id: 1, title: "Spec", url: "https://example.com/spec", notes: "", created_by: LEAD, created_at: "2026-12-12T10:00:00Z" },
      { id: 2, title: "Bad", url: "javascript:alert(1)", notes: "", created_by: LEAD, created_at: "2026-12-12T10:00:00Z" },
    ]);
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: /Related Resources/ }));
    const region = screen.getByRole("region", { name: "Related Resources" });

    const spec = await within(region).findByRole("link", { name: "Spec" });
    expect(spec).toHaveAttribute("rel", "noopener noreferrer");
    expect(within(region).queryByRole("link", { name: "Bad" })).not.toBeInTheDocument();

    fireEvent.change(within(region).getByLabelText("Resource title"), { target: { value: "Doc" } });
    fireEvent.change(within(region).getByLabelText("Link"), { target: { value: "javascript:alert(1)" } });
    fireEvent.click(within(region).getByRole("button", { name: "Add resource" }));
    expect(await within(region).findByText(/full http:\/\/ or https:\/\/ link/)).toBeInTheDocument();
    expect(api.createTaskResource).not.toHaveBeenCalled();
  });
});
