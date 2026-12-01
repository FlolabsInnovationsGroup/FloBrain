import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import { ActivityLogsView } from "./ActivityLogsView";
import { fetchActivityLogs } from "./api";
import { createMockActivityLogs } from "./mockData";

vi.mock("./api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api")>();
  return { ...actual, fetchActivityLogs: vi.fn() };
});

const fetchMock = vi.mocked(fetchActivityLogs);

function rows() {
  return within(screen.getByRole("table")).getAllByRole("row").slice(1);
}

function select(label: string) {
  return screen.getByRole("combobox", { name: label });
}

async function renderLoaded() {
  renderWithProviders(<ActivityLogsView />);
  await screen.findByRole("table");
}

beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockImplementation(async () => createMockActivityLogs(new Date()));
});

describe("ActivityLogsView", () => {
  it("shows the heading, a skeleton while loading, then summary cards", async () => {
    renderWithProviders(<ActivityLogsView />);

    expect(screen.getByRole("heading", { level: 2, name: "Time & Activity Log" })).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Loading activity logs" })).toBeInTheDocument();

    await screen.findByRole("table");
    const total = screen.getByRole("heading", { name: "Total Activities" }).closest("article")!;
    const today = screen.getByRole("heading", { name: "Today's Activities" }).closest("article")!;
    expect(within(total).getByText("50")).toBeInTheDocument();
    expect(within(today).getByText("08")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Users Active" })).toBeInTheDocument();
  });

  it("renders seven rows per page with the five columns", async () => {
    await renderLoaded();

    const headers = within(screen.getByRole("table")).getAllByRole("columnheader");
    expect(headers.map((h) => h.textContent)).toEqual([
      "Time",
      "User",
      "Activity Type",
      "Details",
      "Time Spent",
    ]);
    expect(rows()).toHaveLength(7);
    expect(within(rows()[0]).getByText("Ceren Genc")).toBeInTheDocument();
    expect(within(rows()[0]).getByText("(Team Lead)")).toBeInTheDocument();
    expect(within(rows()[0]).getByText('Created Project "Flohealth"')).toBeInTheDocument();
    expect(within(rows()[0]).getByText("16 Mins")).toBeInTheDocument();
  });

  it("paginates with prev/next, page numbers and an ellipsis", async () => {
    await renderLoaded();
    const pages = screen.getByRole("navigation", { name: "Activity log pages" });

    expect(screen.getByText("Showing 1 to 7 of 50 activities")).toBeInTheDocument();
    expect(within(pages).getByRole("button", { name: "Previous page" })).toBeDisabled();
    expect(within(pages).getByRole("button", { name: "Page 1" })).toHaveAttribute("aria-current", "page");
    expect(within(pages).getByText("…")).toBeInTheDocument();

    fireEvent.click(within(pages).getByRole("button", { name: "Next page" }));
    expect(screen.getByText("Showing 8 to 14 of 50 activities")).toBeInTheDocument();

    fireEvent.click(within(pages).getByRole("button", { name: "Page 8" }));
    expect(screen.getByText("Showing 50 to 50 of 50 activities")).toBeInTheDocument();
    expect(rows()).toHaveLength(1);
    expect(within(pages).getByRole("button", { name: "Next page" })).toBeDisabled();
  });

  it("filters by each dropdown, combines them and resets to page 1", async () => {
    await renderLoaded();
    fireEvent.click(screen.getByRole("button", { name: "Page 3" }));

    fireEvent.change(select("Filter by activity type"), { target: { value: "Logged Time" } });
    expect(screen.getByText(/^Showing 1 to \d+ of \d+ activit/)).toBeInTheDocument();
    for (const row of rows()) expect(within(row).getByText("Logged Time")).toBeInTheDocument();

    const data = createMockActivityLogs(new Date());
    const teamId = data.find((log) => log.activity_type === "Logged Time")!.team_id!;
    const combined = data.filter(
      (log) => log.activity_type === "Logged Time" && log.team_id === teamId,
    ).length;
    fireEvent.change(select("Filter by team"), { target: { value: teamId } });
    expect(screen.getByText(new RegExp(`of ${combined} activit`))).toBeInTheDocument();
    for (const row of rows()) {
      expect(within(row).getByText("Logged Time")).toBeInTheDocument();
    }

    // Reset each to its "All" option.
    fireEvent.change(select("Filter by activity type"), { target: { value: "" } });
    fireEvent.change(select("Filter by team"), { target: { value: "" } });
    expect(screen.getByText("Showing 1 to 7 of 50 activities")).toBeInTheDocument();

    fireEvent.change(select("Filter by intern"), { target: { value: "user-chilo" } });
    for (const row of rows()) expect(within(row).getByText("Chilo")).toBeInTheDocument();
    fireEvent.change(select("Filter by intern"), { target: { value: "" } });

    fireEvent.change(select("Filter by project"), { target: { value: "project-flohealth" } });
    const expected = createMockActivityLogs(new Date()).filter(
      (log) => log.project_id === "project-flohealth",
    ).length;
    expect(
      screen.getByText(`Showing 1 to ${Math.min(7, expected)} of ${expected} activities`),
    ).toBeInTheDocument();
  });

  it("shows an empty state with a clear action when no records match", async () => {
    await renderLoaded();

    fireEvent.change(select("Filter by intern"), { target: { value: "user-ceren" } });
    fireEvent.change(select("Filter by team"), { target: { value: "team-backend" } });

    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.getByText("No matching activity")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(await screen.findByRole("table")).toBeInTheDocument();
    expect(select("Filter by intern")).toHaveValue("");
  });

  it("shows an empty state when there is no activity at all", async () => {
    fetchMock.mockResolvedValue([]);
    renderWithProviders(<ActivityLogsView />);

    expect(await screen.findByText("No activity yet")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows an error with a working retry", async () => {
    fetchMock.mockRejectedValueOnce(new Error("network"));
    renderWithProviders(<ActivityLogsView />);

    const alert = await screen.findByRole("alert");
    expect(within(alert).getByText("Couldn't load activity logs")).toBeInTheDocument();

    fireEvent.click(within(alert).getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(screen.getByRole("table")).toBeInTheDocument());
  });
});
