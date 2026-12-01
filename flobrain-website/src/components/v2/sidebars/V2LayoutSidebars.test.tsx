import { fireEvent, render, screen, within } from "@testing-library/react";
import { usePathname } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";
import V2Layout from "@/app/(v2)/layout";

const LEADERSHIP_ROUTES = [
  "/leadership/dashboard",
  "/leadership/interns",
  "/leadership/teams",
  "/leadership/projects",
  "/leadership/tasks",
  "/leadership/scorecard",
  "/leadership/activity",
  "/leadership/teams/new",
];

function renderAt(path: string, content = "Page content") {
  vi.mocked(usePathname).mockReturnValue(path);
  return render(
    <V2Layout>
      <p>{content}</p>
    </V2Layout>,
  );
}

function leftPanel() {
  return screen.getByRole("complementary", { name: "Left panel" });
}

function rightPanel() {
  return screen.getByRole("complementary", { name: "Right panel" });
}

beforeEach(() => {
  vi.mocked(usePathname).mockReturnValue("/");
});

describe("V2 layout shared sidebars", () => {
  it.each(LEADERSHIP_ROUTES)("renders exactly one of each sidebar on %s", (path) => {
    renderAt(path);

    expect(screen.getAllByRole("complementary", { name: "Left panel" })).toHaveLength(1);
    expect(screen.getAllByRole("complementary", { name: "Right panel" })).toHaveLength(1);
    expect(within(leftPanel()).getByText("Chat Rooms")).toBeInTheDocument();
    expect(within(rightPanel()).getByText("Flo-Timer")).toBeInTheDocument();
    expect(screen.getByText("Page content")).toBeInTheDocument();
  });

  it("keeps sidebar state while navigating between Leadership tabs", () => {
    const { rerender } = renderAt("/leadership/projects");
    const search = within(leftPanel()).getByRole("textbox", { name: "Search groups and teams" });
    fireEvent.change(search, { target: { value: "design" } });

    for (const path of LEADERSHIP_ROUTES) {
      vi.mocked(usePathname).mockReturnValue(path);
      rerender(
        <V2Layout>
          <p>{path}</p>
        </V2Layout>,
      );

      const current = within(leftPanel()).getByRole("textbox", { name: "Search groups and teams" });
      // Same DOM node: the sidebar was not remounted.
      expect(current).toBe(search);
      expect(current).toHaveValue("design");
      expect(within(leftPanel()).getByText("Design Team")).toBeInTheDocument();
      expect(within(leftPanel()).queryByText("Legal Team")).not.toBeInTheDocument();
      expect(screen.getByText(path)).toBeInTheDocument();
    }
  });

  it("leaves the sidebar slots empty on routes without sidebars", () => {
    renderAt("/tasks");

    expect(screen.queryByRole("complementary", { name: "Left panel" })).not.toBeInTheDocument();
    expect(screen.queryByText("Flo-Timer")).not.toBeInTheDocument();
  });
});
