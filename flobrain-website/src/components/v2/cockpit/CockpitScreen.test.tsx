import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { CockpitScreen } from "./CockpitScreen";
import type { CockpitState } from "./cockpitData";

vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => ({ isAuthenticated: true, isLoading: false }),
}));
vi.mock("@/lib/v2-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/v2-api")>()),
  fetchProfileName: vi.fn(async () => ({ fullName: "Alex Morgan" })),
}));

const now = new Date(2026, 10, 30, 15, 0);

function renderCockpit(state: CockpitState) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const ui: ReactNode = <CockpitScreen state={state} now={now} />;
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

describe("CockpitScreen", () => {
  it("shows hours, weekly target, five tasks, the team and module links", async () => {
    renderCockpit("default");
    expect(
      await screen.findByRole("heading", { name: "Good afternoon, Alex" })
    ).toBeInTheDocument();
    expect(screen.getByText("Week 13 of your internship · Mon 30 Nov")).toBeInTheDocument();
    expect(screen.getByText("188 h")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "7 of 10 weekly tasks completed" })).toBeInTheDocument();
    expect(screen.getByText("Set by your Team Lead · Last week 9 of 10")).toBeInTheDocument();
    expect(screen.getByText("5 of 8 open, soonest deadline first")).toBeInTheDocument();
    expect(screen.getByText(/^Overdue · /)).toBeInTheDocument();
    expect(screen.getByText("Due today")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Message Jordan/ })).toHaveAttribute(
      "href",
      "/chats/rooms/product-design-team"
    );
    const modules = screen.getByRole("navigation", { name: "Go to a module" });
    expect(modules.querySelectorAll("a")).toHaveLength(5);
  });

  it("welcomes a new member with empty blocks", async () => {
    renderCockpit("empty");
    expect(
      await screen.findByRole("heading", { name: "Welcome to FloBrain, Alex" })
    ).toBeInTheDocument();
    expect(screen.getByText("No weekly target yet")).toBeInTheDocument();
    expect(screen.getByText("No open tasks")).toBeInTheDocument();
    expect(screen.getByText("Not on a team yet")).toBeInTheDocument();
  });

  it("shows skeletons while loading", () => {
    renderCockpit("loading");
    expect(screen.getByRole("status", { name: "Loading internship hours" })).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Loading current tasks" })).toBeInTheDocument();
    expect(screen.getByText("Your internship at a glance · Updating…")).toBeInTheDocument();
  });
});
