import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/render";
import { MyTasksView } from "./MyTasksView";

vi.mock("@/lib/v2-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/v2-api")>();
  return {
    ...actual,
    fetchTasksAssignedToMe: vi.fn().mockResolvedValue([]),
    fetchTasksCreatedByMe: vi.fn().mockResolvedValue([]),
  };
});

describe("MyTasksView", () => {
  it("falls back to the prototype rows when the API returns nothing", async () => {
    renderWithProviders(<MyTasksView />);

    expect(await screen.findByText("8 tasks")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Update Product Structure and Web Experience" })
    ).toHaveAttribute("href", "/tasks/my-task-1");
  });
});
