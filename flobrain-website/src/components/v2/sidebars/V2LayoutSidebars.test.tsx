import { screen } from "@testing-library/react";
import { usePathname } from "next/navigation";
import { describe, expect, it, vi } from "vitest";
import V2Layout from "@/app/(v2)/layout";
import { renderWithProviders } from "@/test/render";

const ROUTES = [
  "/leadership/dashboard",
  "/leadership/projects",
  "/leadership/projects/new",
  "/leadership/activity",
  "/calendar",
  "/docs",
  "/tasks",
];

describe("V2 layout", () => {
  it.each(ROUTES)("renders the global shell without the old side panels on %s", (path) => {
    vi.mocked(usePathname).mockReturnValue(path);
    renderWithProviders(
      <V2Layout>
        <p>Page content</p>
      </V2Layout>,
    );

    expect(screen.getByText("Page content")).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Sidebar" })).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Quick tools" })).toBeInTheDocument();
    expect(screen.queryByRole("complementary", { name: "Left panel" })).not.toBeInTheDocument();
    expect(screen.queryByRole("complementary", { name: "Right panel" })).not.toBeInTheDocument();
    expect(screen.queryByText("Chat Rooms")).not.toBeInTheDocument();
  });
});
