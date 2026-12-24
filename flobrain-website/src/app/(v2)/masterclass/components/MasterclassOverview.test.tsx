import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { leadershipKeys } from "@/lib/api/leadership";
import type { MasterclassAssignmentApi } from "@/lib/api/masterclasses";
import { MasterclassOverview } from "./MasterclassOverview";

const api = vi.hoisted(() => ({
  fetchAssignedMasterclasses: vi.fn(),
  fetchMasterclasses: vi.fn(),
  updateMasterclassProgress: vi.fn(),
  assignMasterclass: vi.fn(),
  fetchUserDirectory: vi.fn(),
}));

vi.mock("@/lib/api/masterclasses", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/masterclasses")>();
  return {
    ...actual,
    fetchAssignedMasterclasses: api.fetchAssignedMasterclasses,
    fetchMasterclasses: api.fetchMasterclasses,
    updateMasterclassProgress: api.updateMasterclassProgress,
    assignMasterclass: api.assignMasterclass,
  };
});
vi.mock("@/lib/api/users", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/users")>();
  return { ...actual, fetchUserDirectory: api.fetchUserDirectory };
});

function assignment(id: string, name: string, extra: Partial<MasterclassAssignmentApi> = {}): MasterclassAssignmentApi {
  return {
    id: 1,
    masterclass: { notion_id: id, name, url: `https://www.notion.so/${id}` },
    assigned_by_name: null,
    due_date: null,
    status: "not_started",
    progress: 0,
    completed_at: null,
    ...extra,
  };
}

function forbidden() {
  return new AxiosError("Forbidden", "ERR_BAD_REQUEST", undefined, undefined, {
    status: 403,
    statusText: "Forbidden",
    data: { detail: "Only workspace admins and team leads can assign masterclasses." },
    headers: {},
    config: { headers: new AxiosHeaders() },
  });
}

function renderPage(client = new QueryClient({ defaultOptions: { queries: { retry: false } } })) {
  return render(
    <QueryClientProvider client={client}>
      <MasterclassOverview />
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  api.fetchAssignedMasterclasses.mockResolvedValue({
    count: 2,
    results: [
      assignment("b", "Workflow Orchestration", { status: "in_progress", progress: 40, assigned_by_name: "Lead" }),
      assignment("a", "AI Foundations"),
    ],
  });
  api.fetchMasterclasses.mockResolvedValue({
    results: [{ notion_id: "a", name: "AI Foundations", url: "javascript:alert(1)" }],
    pagination: { count: 1, page: 1, page_size: 25, total_pages: 1, has_next: false, has_previous: false },
  });
  api.fetchUserDirectory.mockResolvedValue({
    results: [
      { id: "u1", name: "Ivy Intern", handle: "@ivy", initials: "II", online: false, email: "", designation: "", specialization: "", notion_role: "", teams: [{ id: 1, name: "Team A", role: "intern" }] },
    ],
    pagination: { count: 1, page: 1, page_size: 50, total_pages: 1, has_next: false, has_previous: false },
  });
});

describe("MasterclassOverview", { timeout: 30000 }, () => {
  it("lists assigned masterclasses sorted A-Z with Notion links", async () => {
    renderPage();
    expect(await screen.findByText("2 Masterclasses")).toBeInTheDocument();
    const rows = screen.getAllByRole("row").slice(1);
    expect(within(rows[0]).getByText("AI Foundations")).toBeInTheDocument();
    expect(within(rows[1]).getByText("Workflow Orchestration")).toBeInTheDocument();
    const links = screen.getAllByRole("link", { name: /Open in Notion/ });
    expect(links[0]).toHaveAttribute("href", "https://www.notion.so/a");
    expect(links[0]).toHaveAttribute("rel", "noopener noreferrer");

    fireEvent.change(screen.getByRole("combobox", { name: "Sort masterclasses" }), { target: { value: "desc" } });
    expect(within(screen.getAllByRole("row")[1]).getByText("Workflow Orchestration")).toBeInTheDocument();
  });

  it("saves progress; completed forces 100%", async () => {
    api.updateMasterclassProgress.mockResolvedValue(assignment("a", "AI Foundations", { status: "completed", progress: 100 }));
    renderPage();
    fireEvent.change(await screen.findByLabelText("Status of AI Foundations"), { target: { value: "completed" } });
    expect(screen.getByLabelText("Progress of AI Foundations in percent")).toHaveValue(100);
    const row = screen.getByLabelText("Status of AI Foundations").closest("tr")!;
    fireEvent.click(within(row).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(api.updateMasterclassProgress).toHaveBeenCalledWith("a", "completed", 100));
  });

  it("refreshes the intern dashboard after a progress save", async () => {
    api.updateMasterclassProgress.mockResolvedValue(assignment("a", "AI Foundations", { status: "completed", progress: 100 }));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const invalidate = vi.spyOn(client, "invalidateQueries");
    renderPage(client);
    fireEvent.change(await screen.findByLabelText("Status of AI Foundations"), { target: { value: "completed" } });
    const row = screen.getByLabelText("Status of AI Foundations").closest("tr")!;
    fireEvent.click(within(row).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(invalidate).toHaveBeenCalledWith({ queryKey: leadershipKeys.internDashboard }));
  });

  it("does not send 100% while a masterclass is in progress", async () => {
    api.updateMasterclassProgress.mockResolvedValue(
      assignment("b", "Workflow Orchestration", { status: "in_progress", progress: 99 })
    );
    renderPage();
    const progress = await screen.findByLabelText("Progress of Workflow Orchestration in percent");
    const row = progress.closest("tr")!;
    const save = within(row).getByRole("button", { name: "Save" });

    fireEvent.change(progress, { target: { value: "100" } });
    expect(within(row).getByText("Mark the masterclass completed to record 100% progress.")).toBeInTheDocument();
    expect(save).toBeDisabled();

    // Completed pins 100; going back to in progress drops to the highest value the backend accepts.
    const status = screen.getByLabelText("Status of Workflow Orchestration");
    fireEvent.change(status, { target: { value: "completed" } });
    expect(progress).toHaveValue(100);
    fireEvent.change(status, { target: { value: "in_progress" } });
    expect(progress).toHaveValue(99);
    expect(save).toBeEnabled();
    fireEvent.click(save);
    await waitFor(() => expect(api.updateMasterclassProgress).toHaveBeenCalledWith("b", "in_progress", 99));
  });

  it("shows the empty and error states", async () => {
    api.fetchAssignedMasterclasses.mockResolvedValueOnce({ count: 0, results: [] });
    const { unmount } = renderPage();
    expect(await screen.findByText("No masterclasses assigned to you yet")).toBeInTheDocument();
    unmount();
    api.fetchAssignedMasterclasses.mockRejectedValueOnce(new Error("boom"));
    renderPage();
    expect(await screen.findByRole("alert")).toHaveTextContent("We couldn't load your masterclasses");
  });

  it("does not render unsafe links and hides Assign after a 403", async () => {
    api.assignMasterclass.mockRejectedValue(forbidden());
    renderPage();
    fireEvent.click(screen.getByRole("tab", { name: "All masterclasses" }));
    expect(await screen.findByText("Link unavailable")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Assign AI Foundations" }));
    fireEvent.click(await screen.findByLabelText("Ivy Intern"));
    fireEvent.click(screen.getByRole("button", { name: "Assign (1)" }));
    await waitFor(() => expect(api.assignMasterclass).toHaveBeenCalledWith("a", { user_ids: ["u1"], due_date: null }));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Assign AI Foundations" })).not.toBeInTheDocument());
  });
});
