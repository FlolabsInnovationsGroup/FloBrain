import type { ReactElement } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createTestQueryClient, renderWithProviders } from "@/test/render";
import { apiClient } from "@/lib/axios";
import { ThemeProvider } from "@/components/providers/ThemeProvider";
import { internDashboardKey } from "@/components/v2/internDashboardApi";
import { MasterclassOverview } from "./MasterclassOverview";
import { masterclassKeys, type MasterclassAssignmentApi } from "./masterclassApi";

vi.mock("@/lib/axios", () => ({
  apiClient: { get: vi.fn(), patch: vi.fn() },
}));

const mockGet = vi.mocked(apiClient.get);
const mockPatch = vi.mocked(apiClient.patch);

function assignment(
  overrides: Partial<MasterclassAssignmentApi> & {
    notion_id: string;
    name: string;
    url?: string;
  }
): MasterclassAssignmentApi {
  const { notion_id, name, url = `https://www.notion.so/${notion_id}`, ...rest } =
    overrides;
  return {
    id: 1,
    masterclass: { notion_id, name, url },
    assigned_by_name: "lead",
    due_date: null,
    status: "not_started",
    progress: 0,
    completed_at: null,
    assignment_source: "explicit",
    ...rest,
  };
}

const ROBOTICS = assignment({
  id: 11,
  notion_id: "aaaaaaaa-0000-0000-0000-000000000001",
  name: "Robotics Basics",
  status: "in_progress",
  progress: 40,
  due_date: "2026-12-20",
});
const AI = assignment({
  id: 12,
  notion_id: "aaaaaaaa-0000-0000-0000-000000000002",
  name: "AI Fundamentals",
  status: "completed",
  progress: 100,
  completed_at: "2026-12-01T10:00:00Z",
});
// Team-linked in Notion with no assignment row yet: id is null.
const DESIGN = assignment({
  id: null,
  notion_id: "aaaaaaaa-0000-0000-0000-000000000003",
  name: "Design Thinking",
  url: "",
  assigned_by_name: null,
  assignment_source: "notion_team",
});

function respondWith(results: MasterclassAssignmentApi[]) {
  mockGet.mockResolvedValue({ data: { count: results.length, results } });
}

/** Like renderWithProviders, but the test keeps the QueryClient to inspect it. */
function renderWithClient(ui: ReactElement, client: QueryClient) {
  return render(
    <QueryClientProvider client={client}>
      <ThemeProvider>{ui}</ThemeProvider>
    </QueryClientProvider>
  );
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

function bodyRows() {
  // The first row is the header.
  return screen.getAllByRole("row").slice(1);
}

describe("MasterclassOverview", () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockPatch.mockReset();
  });

  it("shows a loading skeleton while the request is pending", () => {
    mockGet.mockReturnValue(new Promise(() => {}));
    renderWithProviders(<MasterclassOverview />);

    expect(screen.getAllByTestId("masterclass-skeleton-row")).toHaveLength(5);
    expect(screen.getByRole("table").closest("[aria-busy]")).toHaveAttribute(
      "aria-busy",
      "true"
    );
    expect(screen.getByRole("combobox", { name: "Sort masterclasses" })).toBeDisabled();
    expect(mockGet).toHaveBeenCalledWith("/api/masterclasses/assigned-to-me/");
  });

  it("renders real assignments with status, progress, due date and Notion link", async () => {
    respondWith([ROBOTICS, AI, DESIGN]);
    renderWithProviders(<MasterclassOverview />);

    expect(await screen.findByText("3 Masterclasses")).toBeInTheDocument();
    for (const name of ["Title", "Status", "Progress", "Due date", "Notion Page"]) {
      expect(screen.getByRole("columnheader", { name })).toBeInTheDocument();
    }

    const rows = bodyRows();
    expect(rows).toHaveLength(3);

    // Sorted A-Z by default.
    expect(within(rows[0]).getByText("AI Fundamentals")).toBeInTheDocument();
    expect(within(rows[1]).getByText("Design Thinking")).toBeInTheDocument();
    expect(within(rows[2]).getByText("Robotics Basics")).toBeInTheDocument();

    const robotics = rows[2];
    expect(within(robotics).getByText("In progress")).toBeInTheDocument();
    expect(
      within(robotics).getByRole("progressbar", { name: "Robotics Basics progress" })
    ).toHaveAttribute("aria-valuenow", "40");
    expect(within(robotics).getByText("40%")).toBeInTheDocument();
    expect(within(robotics).getByText("Dec 20, 2026")).toBeInTheDocument();
    const link = within(robotics).getByRole("link", { name: "Open in Notion" });
    expect(link).toHaveAttribute("href", ROBOTICS.masterclass.url);
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");

    expect(within(rows[0]).getByText("Completed")).toBeInTheDocument();
    expect(within(rows[0]).getByText("100%")).toBeInTheDocument();

    // Team-linked row (id null) still renders, with defaults and no link.
    const design = rows[1];
    expect(within(design).getByText("Not started")).toBeInTheDocument();
    expect(within(design).getByText("0%")).toBeInTheDocument();
    expect(within(design).getByText("—")).toBeInTheDocument();
    expect(within(design).getByText("Link unavailable")).toBeInTheDocument();
  });

  it("maps legacy spaced status values to the current labels", async () => {
    respondWith([
      { ...ROBOTICS, status: "in progress" as unknown as MasterclassAssignmentApi["status"] },
    ]);
    renderWithProviders(<MasterclassOverview />);

    expect(await screen.findByText("In progress")).toBeInTheDocument();
    expect(screen.getByText("1 Masterclass")).toBeInTheDocument();
  });

  it("reverses the sort order when Z-A is selected", async () => {
    respondWith([AI, ROBOTICS, DESIGN]);
    renderWithProviders(<MasterclassOverview />);
    await screen.findByText("Robotics Basics");

    const sort = screen.getByRole("combobox", { name: "Sort masterclasses" });
    expect(sort).toHaveValue("asc");
    fireEvent.change(sort, { target: { value: "desc" } });

    const rows = bodyRows();
    expect(within(rows[0]).getByText("Robotics Basics")).toBeInTheDocument();
    expect(within(rows[2]).getByText("AI Fundamentals")).toBeInTheDocument();
  });

  it("shows the empty state when nothing is assigned", async () => {
    respondWith([]);
    renderWithProviders(<MasterclassOverview />);

    expect(
      await screen.findByText("No masterclasses assigned to you yet")
    ).toBeInTheDocument();
    expect(screen.getByText("0 Masterclasses")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows an error with a working retry", async () => {
    mockGet.mockRejectedValueOnce(new Error("Network Error"));
    renderWithProviders(<MasterclassOverview />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("We couldn't load your masterclasses");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();

    respondWith([AI]);
    fireEvent.click(within(alert).getByRole("button", { name: "Try again" }));

    expect(await screen.findByText("AI Fundamentals")).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("lets the intern update their own progress", async () => {
    respondWith([ROBOTICS]);
    mockPatch.mockResolvedValue({
      data: {
        id: 11,
        masterclass: ROBOTICS.masterclass,
        assigned_by_name: "lead",
        due_date: "2026-12-20",
        status: "in_progress",
        progress: 75,
        completed_at: null,
      },
    });
    renderWithProviders(<MasterclassOverview />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Update progress for Robotics Basics" })
    );
    fireEvent.change(screen.getByRole("spinbutton", { name: "Progress for Robotics Basics" }), {
      target: { value: "75" },
    });
    // After the save the list is refetched; the backend now returns the new value.
    respondWith([{ ...ROBOTICS, progress: 75 }]);
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(mockPatch).toHaveBeenCalledWith(
        `/api/masterclasses/${ROBOTICS.masterclass.notion_id}/progress/`,
        { status: "in_progress", progress: 75 }
      )
    );
    await waitFor(() =>
      expect(
        screen.getByRole("progressbar", { name: "Robotics Basics progress" })
      ).toHaveAttribute("aria-valuenow", "75")
    );
    // The editor closes after a successful save.
    expect(screen.queryByRole("button", { name: "Save" })).not.toBeInTheDocument();
  });

  it("sets progress to 100 when Completed is chosen and 0 for Not started", async () => {
    respondWith([DESIGN]);
    mockPatch.mockResolvedValue({
      data: {
        ...DESIGN,
        id: 99,
        status: "completed",
        progress: 100,
        completed_at: "2026-12-14T09:00:00Z",
        assignment_source: undefined,
      },
    });
    renderWithProviders(<MasterclassOverview />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Update progress for Design Thinking" })
    );
    const status = screen.getByRole("combobox", { name: "Status for Design Thinking" });
    const progress = screen.getByRole("spinbutton", { name: "Progress for Design Thinking" });

    fireEvent.change(status, { target: { value: "completed" } });
    expect(progress).toHaveValue(100);
    fireEvent.change(status, { target: { value: "not_started" } });
    expect(progress).toHaveValue(0);
    fireEvent.change(status, { target: { value: "completed" } });

    respondWith([
      { ...DESIGN, id: 99, status: "completed", progress: 100, assignment_source: "explicit" },
    ]);
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(mockPatch).toHaveBeenCalledWith(
        `/api/masterclasses/${DESIGN.masterclass.notion_id}/progress/`,
        { status: "completed", progress: 100 }
      )
    );
    await waitFor(() =>
      expect(
        screen.getByRole("progressbar", { name: "Design Thinking progress" })
      ).toHaveAttribute("aria-valuenow", "100")
    );
    expect(screen.getByText("Completed")).toBeInTheDocument();
  });

  it("blocks 100% while in progress without calling the API", async () => {
    respondWith([ROBOTICS]);
    renderWithProviders(<MasterclassOverview />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Update progress for Robotics Basics" })
    );
    fireEvent.change(screen.getByRole("spinbutton", { name: "Progress for Robotics Basics" }), {
      target: { value: "100" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Mark the masterclass completed to record 100% progress."
    );
    expect(mockPatch).not.toHaveBeenCalled();
  });

  it("shows the backend 400 message and keeps the old values", async () => {
    respondWith([ROBOTICS]);
    mockPatch.mockRejectedValue({
      response: {
        status: 400,
        data: {
          detail: { non_field_errors: ["Completed masterclasses must have 100% progress."] },
        },
      },
    });
    renderWithProviders(<MasterclassOverview />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Update progress for Robotics Basics" })
    );
    fireEvent.change(screen.getByRole("spinbutton", { name: "Progress for Robotics Basics" }), {
      target: { value: "60" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Completed masterclasses must have 100% progress."
    );
    expect(
      screen.getByRole("progressbar", { name: "Robotics Basics progress" })
    ).toHaveAttribute("aria-valuenow", "40");
    expect(screen.getByRole("button", { name: "Save" })).toBeEnabled();
  });

  it("explains a 404 as no longer available", async () => {
    respondWith([ROBOTICS]);
    mockPatch.mockRejectedValue({
      response: { status: 404, data: { detail: "Masterclass not found." } },
    });
    renderWithProviders(<MasterclassOverview />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Update progress for Robotics Basics" })
    );
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This masterclass is no longer available."
    );
  });
  it("invalidates the intern dashboard query after a successful save", async () => {
    // Default gcTime so the seeded dashboard entry is not garbage-collected
    // before the save (it has no observer on this page).
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });
    // The key /intern-dashboard reads (GET /api/me/intern-dashboard/).
    expect(internDashboardKey).toEqual(["v2", "me", "intern-dashboard"]);
    client.setQueryData(internDashboardKey, { masterclasses_assigned: 1 });
    const invalidate = vi.spyOn(client, "invalidateQueries");

    respondWith([ROBOTICS]);
    mockPatch.mockResolvedValue({ data: { ...ROBOTICS, progress: 50 } });
    renderWithClient(<MasterclassOverview />, client);

    fireEvent.click(
      await screen.findByRole("button", { name: "Update progress for Robotics Basics" })
    );
    expect(client.getQueryState(internDashboardKey)?.isInvalidated).toBe(false);
    fireEvent.change(screen.getByRole("spinbutton", { name: "Progress for Robotics Basics" }), {
      target: { value: "50" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(invalidate).toHaveBeenCalledWith({ queryKey: internDashboardKey })
    );
    expect(client.getQueryState(internDashboardKey)?.isInvalidated).toBe(true);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: masterclassKeys.all });
  });

  it("locks every row toggle while a save is pending and only closes its own editor", async () => {
    respondWith([ROBOTICS, AI]);
    const patch = deferred<{ data: MasterclassAssignmentApi }>();
    mockPatch.mockReturnValue(patch.promise);
    renderWithProviders(<MasterclassOverview />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Update progress for Robotics Basics" })
    );
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    // While the PATCH is in flight the editor cannot be closed or swapped for
    // another row's, so its result and any error stay visible.
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Close progress editor for Robotics Basics" })
      ).toBeDisabled()
    );
    expect(
      screen.getByRole("button", { name: "Update progress for AI Fundamentals" })
    ).toBeDisabled();
    expect(screen.getByRole("button", { name: "Saving…" })).toBeDisabled();

    respondWith([{ ...ROBOTICS, progress: 40 }, AI]);
    await act(async () => {
      patch.resolve({ data: { ...ROBOTICS } });
    });

    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Update progress for AI Fundamentals" })
      ).toBeEnabled()
    );
    expect(screen.queryByRole("button", { name: "Save" })).not.toBeInTheDocument();
  });

  it("returns focus to the row's Update button and announces the save", async () => {
    respondWith([ROBOTICS]);
    mockPatch.mockResolvedValue({ data: { ...ROBOTICS, progress: 60 } });
    renderWithProviders(<MasterclassOverview />);

    const toggle = await screen.findByRole("button", {
      name: "Update progress for Robotics Basics",
    });
    fireEvent.click(toggle);
    fireEvent.change(screen.getByRole("spinbutton", { name: "Progress for Robotics Basics" }), {
      target: { value: "60" },
    });
    respondWith([{ ...ROBOTICS, progress: 60 }]);
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Update progress for Robotics Basics" })
      ).toHaveFocus()
    );
    expect(screen.getByRole("status")).toHaveTextContent(
      "Progress saved for Robotics Basics."
    );
  });

  it("returns focus to the row's Update button on Cancel", async () => {
    respondWith([ROBOTICS]);
    renderWithProviders(<MasterclassOverview />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Update progress for Robotics Basics" })
    );
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(
      screen.getByRole("button", { name: "Update progress for Robotics Basics" })
    ).toHaveFocus();
    expect(screen.queryByRole("form")).not.toBeInTheDocument();
  });

  it("keeps showing loaded data with a banner when a background refetch fails", async () => {
    const client = createTestQueryClient();
    respondWith([ROBOTICS, AI]);
    renderWithClient(<MasterclassOverview />, client);
    expect(await screen.findByText("2 Masterclasses")).toBeInTheDocument();

    mockGet.mockRejectedValueOnce(new Error("Network Error"));
    await act(async () => {
      await client.refetchQueries({ queryKey: masterclassKeys.assignedToMe });
    });

    const banner = await screen.findByRole("alert");
    expect(banner).toHaveTextContent("Couldn't refresh. Showing the last loaded data.");
    // The table and the count survive; no full-page error.
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByText("2 Masterclasses")).toBeInTheDocument();
    expect(screen.queryByText("We couldn't load your masterclasses")).not.toBeInTheDocument();

    respondWith([ROBOTICS, AI]);
    fireEvent.click(within(banner).getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(screen.queryByRole("alert")).not.toBeInTheDocument());
    expect(screen.getByText("2 Masterclasses")).toBeInTheDocument();
  });
});
