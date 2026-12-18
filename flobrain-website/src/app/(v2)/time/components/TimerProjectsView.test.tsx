import { render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";

vi.mock("@/lib/v2-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/v2-api")>();
  return {
    ...actual,
    fetchProjects: vi.fn(async () => [
      { id: 1, name: "Apollo", status: "on_track" },
      { id: 2, name: "Borealis", status: "at_risk" },
      { id: 3, name: "Cygnus", status: "completed" },
    ]),
    // `status` holds stored values; only `ui_status` uses the V2 vocabulary.
    fetchTasksAssignedToMe: vi.fn(async () => [
      { id: 1, status: "done", ui_status: "completed" },
      { id: 2, status: "done", ui_status: "completed" },
      { id: 3, status: "in_progress", ui_status: "active" },
    ]),
  };
});

vi.mock("./timeEntries", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./timeEntries")>();
  return { ...actual, fetchEntries: vi.fn(async () => []) };
});

vi.mock("./TimerShell", () => ({ TimerAside: () => null }));

import { TimerProjectsView } from "./TimerProjectsView";

function stat(label: string) {
  const card = screen.getByText(label).parentElement as HTMLElement;
  return within(card).getByRole("strong", { hidden: true });
}

describe("TimerProjectsView summary", () => {
  it("counts completed tasks by ui_status and active projects as not completed", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <TimerProjectsView />
      </QueryClientProvider>
    );

    expect(await screen.findByText("Cygnus")).toBeInTheDocument();
    expect(stat("COMPLETED TASKS")).toHaveTextContent("2");
    expect(stat("ACTIVE PROJECTS")).toHaveTextContent("2");
    expect(stat("COMPLETED PROJECTS")).toHaveTextContent("1");
  });
});
