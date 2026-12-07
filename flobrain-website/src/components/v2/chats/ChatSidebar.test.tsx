import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useAuth } from "@/contexts/AuthContext";
import { ChatSidebar, isChatNavActive } from "./ChatSidebar";

vi.mock("@/contexts/AuthContext", () => ({ useAuth: vi.fn() }));
vi.mock("@/lib/v2-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/v2-api")>()),
  fetchChats: vi.fn(async () => [
    { id: 1, title: "Website launch plan", timestamp: "2026-11-29T10:00:00Z", messages: [] },
    { id: 2, title: "Benefits of UX design", timestamp: "2026-11-30T10:00:00Z", messages: [] },
  ]),
  fetchProfileName: vi.fn(async () => ({ fullName: "Ada Lovelace" })),
}));

function renderWithQuery(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

function mockAuth(isAuthenticated: boolean) {
  vi.mocked(useAuth).mockReturnValue({
    isAuthenticated,
    isLoading: false,
  } as unknown as ReturnType<typeof useAuth>);
}

describe("isChatNavActive", () => {
  it("keeps Chats active for saved and document chats only", () => {
    expect(isChatNavActive("/ai-buddies", "/ai-buddies")).toBe(false);
    expect(isChatNavActive("/ai-buddies", "/ai-buddies/12")).toBe(true);
    expect(isChatNavActive("/ai-buddies", "/ai-buddies/document")).toBe(true);
    expect(isChatNavActive("/ai-buddies", "/ai-buddies/rooms/product-design-team")).toBe(false);
    expect(isChatNavActive("/ai-buddies/rooms", "/ai-buddies/rooms/product-design-team")).toBe(
      true
    );
    expect(isChatNavActive("/ai-buddies/prompts", "/ai-buddies/prompts")).toBe(true);
  });
});

describe("ChatSidebar", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/ai-buddies/prompts");
  });

  it("lists saved chats newest first and filters them", async () => {
    mockAuth(true);
    renderWithQuery(<ChatSidebar />);
    expect(screen.getByRole("link", { name: "Quick prompts" })).toHaveAttribute(
      "aria-current",
      "page"
    );
    const newest = await screen.findByRole("link", { name: "Benefits of UX design" });
    expect(newest).toHaveAttribute("href", "/ai-buddies/2");
    const titles = screen
      .getAllByRole("link")
      .map((link) => link.textContent)
      .filter((text) => text === "Benefits of UX design" || text === "Website launch plan");
    expect(titles).toEqual(["Benefits of UX design", "Website launch plan"]);
    expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Search chats"), { target: { value: "ux" } });
    expect(screen.queryByRole("link", { name: "Website launch plan" })).not.toBeInTheDocument();
  });

  it("asks a signed-out visitor to sign in", () => {
    mockAuth(false);
    renderWithQuery(<ChatSidebar />);
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/signin");
    expect(screen.getByText("Not signed in")).toBeInTheDocument();
  });
});
