import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() }));
vi.mock("@/lib/axios", () => ({ apiClient: http }));

import UsageSettings from "./index";

function row(id: string, model: string) {
  return {
    id,
    provider: "openai",
    model,
    request_type: "chat_completion",
    prompt_tokens: 1,
    completion_tokens: 1,
    total_tokens: 2,
    estimated_cost_usd: null,
    created_at: "2026-12-01T10:00:00Z",
  };
}

function page(n: number, total: number) {
  return {
    results: [row(`r${n}`, `model-page-${n}`)],
    pagination: { count: total * 20, page: n, page_size: 20, total_pages: total, has_next: n < total, has_previous: n > 1 },
  };
}

function renderUsage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <UsageSettings />
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.resetAllMocks();
});

describe("UsageSettings records pager", () => {
  it("pages through records with prev/next", async () => {
    http.get.mockImplementation((url: string, config?: { params?: { page?: number } }) => {
      if (url === "/api/usage/records/") return Promise.resolve({ data: page(config?.params?.page ?? 1, 2) });
      if (url === "/api/usage/summary/") return Promise.resolve({ data: [] });
      return Promise.reject(new Error("not mocked"));
    });
    renderUsage();

    expect(await screen.findByText("model-page-1")).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("model-page-2")).toBeInTheDocument();
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
    expect(http.get).toHaveBeenCalledWith("/api/usage/records/", { params: { page: 2, page_size: 20 } });
    await waitFor(() => expect(screen.getByRole("button", { name: "Next" })).toBeDisabled());

    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByText("model-page-1")).toBeInTheDocument();
  });

  it("hides the pager for a single page and shows the empty state", async () => {
    http.get.mockImplementation((url: string) => {
      if (url === "/api/usage/records/")
        return Promise.resolve({
          data: { results: [], pagination: { count: 0, page: 1, page_size: 20, total_pages: 0, has_next: false, has_previous: false } },
        });
      if (url === "/api/usage/summary/") return Promise.resolve({ data: [] });
      return Promise.reject(new Error("not mocked"));
    });
    renderUsage();
    expect(await screen.findByText("No requests yet.")).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Requests pages" })).not.toBeInTheDocument();
  });
});
