import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { renderWithProviders } from "@/test/render";
import { toUiTask, type SubmissionStateApi } from "@/lib/api/tasks";
import { MyTaskDetailsScreen } from "./MyTaskDetailsScreen";
import { INTERN, LEAD, detailTask, submissionState, version } from "./taskFixtures";

const api = vi.hoisted(() => ({
  submitTaskSubmission: vi.fn(),
  saveTaskSubmissionDraft: vi.fn(),
  fetchTaskSubmission: vi.fn(),
}));
vi.mock("@/lib/api/tasks", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/tasks")>()),
  ...api,
}));

const task = toUiTask(detailTask());

function renderScreen(submission: SubmissionStateApi, currentUserId = INTERN.id) {
  return renderWithProviders(
    <MyTaskDetailsScreen task={task} taskId={1} submission={submission} currentUserId={currentUserId} />
  );
}

beforeEach(() => {
  for (const fn of Object.values(api)) fn.mockReset();
  api.fetchTaskSubmission.mockResolvedValue(submissionState());
});

describe("MyTaskDetailsScreen", () => {
  it("shows the header, intern pill, breadcrumb, current step and acceptance criteria", () => {
    renderScreen(submissionState());

    expect(screen.getByRole("heading", { name: "Update Product Structure" })).toBeInTheDocument();
    expect(screen.getByText("INTERN VIEW")).toBeInTheDocument();
    expect(screen.getAllByText("FloHealth").length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: /Back to Tasks/i })).toHaveAttribute("href", "/tasks");
    expect(within(screen.getByRole("listitem", { current: "step" })).getByText("In progress")).toBeInTheDocument();
    expect(screen.getByText("Before you submit")).toBeInTheDocument();
    expect(screen.getByText("Mobile layouts included")).toBeInTheDocument();
    expect(screen.getAllByText(LEAD.name).length).toBeGreaterThan(0);
  });

  it("validates and submits work for review as multipart input", async () => {
    api.submitTaskSubmission.mockResolvedValue(
      submissionState({ workflow_status: "in_review", version: 1, current: version(), history: [version()] })
    );
    renderScreen(submissionState());

    fireEvent.click(screen.getByRole("button", { name: "Submit for review" }));
    expect(await screen.findByText("Enter a valid http(s) link to your deliverable.")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Deliverable link/), { target: { value: "javascript:alert(1)" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit for review" }));
    expect(api.submitTaskSubmission).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Deliverable link/), { target: { value: "figma.com/file/abc" } });
    fireEvent.change(screen.getByLabelText(/Deliverable name/), { target: { value: "Onboarding flow" } });
    fireEvent.change(screen.getByLabelText(/^Summary/), { target: { value: "Updated the layouts." } });
    fireEvent.click(screen.getByRole("button", { name: "Submit for review" }));

    await waitFor(() =>
      expect(api.submitTaskSubmission).toHaveBeenCalledWith(1, {
        deliverable_url: "https://figma.com/file/abc",
        note: "Updated the layouts.",
        deliverable_title: "Onboarding flow",
        files: [],
      })
    );
  });

  it("rejects files the backend would refuse", async () => {
    renderScreen(submissionState());
    const input = screen.getByLabelText(/^Files/);
    fireEvent.change(input, { target: { files: [new File(["x"], "virus.exe")] } });
    fireEvent.change(screen.getByLabelText(/Deliverable link/), { target: { value: "https://a.io" } });
    fireEvent.change(screen.getByLabelText(/^Summary/), { target: { value: "Done" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit for review" }));

    expect(await screen.findByText(/file type not allowed/)).toBeInTheDocument();
    expect(api.submitTaskSubmission).not.toHaveBeenCalled();
  });

  it("saves a draft", async () => {
    api.saveTaskSubmissionDraft.mockResolvedValue(version({ status: "draft", version: 0 }));
    renderScreen(submissionState());
    fireEvent.change(screen.getByLabelText(/^Summary/), { target: { value: "Half done" } });
    fireEvent.click(screen.getByRole("button", { name: "Save draft" }));

    await waitFor(() =>
      expect(api.saveTaskSubmissionDraft).toHaveBeenCalledWith(1, {
        deliverable_url: "",
        note: "Half done",
        deliverable_title: "",
        files: [],
      })
    );
    expect(await screen.findByText(/Draft saved/)).toBeInTheDocument();
  });

  it("shows the pending version and lets its author edit it", () => {
    renderScreen(submissionState({ workflow_status: "in_review", version: 1, current: version(), history: [version()] }));

    expect(screen.getByRole("heading", { name: "Your submission" })).toBeInTheDocument();
    expect(screen.getByText(`Waiting for ${LEAD.name}`)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Onboarding flow/ })).toHaveAttribute("href", "https://figma.com/file/abc");

    fireEvent.click(screen.getByRole("button", { name: "Edit submission" }));
    expect(screen.getByRole("heading", { name: "Edit your submission" })).toBeInTheDocument();
    expect(screen.getByLabelText(/Deliverable link/)).toHaveValue("https://figma.com/file/abc");
  });

  it("shows feedback and the requested changes", () => {
    const reviewed = version({
      status: "changes_requested",
      review: {
        decision: "changes_requested",
        reviewer: LEAD,
        reviewed_at: "2026-12-13T09:00:00Z",
        message: "Please resolve these points:",
        requested_changes: ["Add usage examples."],
      },
    });
    renderScreen(submissionState({ workflow_status: "changes_requested", version: 1, current: reviewed, history: [reviewed] }));

    expect(screen.getByRole("heading", { name: "Feedback from your lead" })).toBeInTheDocument();
    expect(screen.getByText("Please resolve these points:")).toBeInTheDocument();
    expect(screen.getByText("Add usage examples.")).toBeInTheDocument();
    expect(screen.getByText(`Changes requested by ${LEAD.name}`)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Edit & resubmit/ }));
    expect(screen.getByRole("button", { name: "Resubmit for review" })).toBeInTheDocument();
  });

  it("shows accepted deliverables when approved and never renders unsafe links", () => {
    const approved = version({
      status: "approved",
      deliverable_url: "javascript:alert(1)",
      review: {
        decision: "approved",
        reviewer: LEAD,
        reviewed_at: "2026-11-22T15:30:00Z",
        message: "Great work",
        requested_changes: [],
      },
    });
    renderScreen(submissionState({ workflow_status: "approved", version: 1, current: approved, history: [approved], can_submit: false }));

    expect(screen.getByRole("heading", { name: "Accepted deliverables" })).toBeInTheDocument();
    expect(screen.getByText(/Great work/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Onboarding flow/ })).not.toBeInTheDocument();
    expect(within(screen.getByRole("listitem", { current: "step" })).getByText("Done")).toBeInTheDocument();
  });

  it("tells non-assignees they cannot submit", () => {
    renderScreen(submissionState({ can_submit: false }), LEAD.id);
    expect(screen.getByText("Only people assigned to this task can submit work for review.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Submit for review" })).not.toBeInTheDocument();
  });
});
