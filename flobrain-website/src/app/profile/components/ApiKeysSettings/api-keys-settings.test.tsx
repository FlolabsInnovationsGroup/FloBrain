import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AxiosError, AxiosHeaders } from "axios";

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() }));
vi.mock("@/lib/axios", () => ({ apiClient: http }));

import ApiKeysSettings from "./index";

const key = {
  id: "k1",
  provider: "openai",
  source: "customer",
  label: "Work",
  scope_id: "u1",
  version: 1,
  state: "active",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

function renderSettings() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ApiKeysSettings />
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.resetAllMocks();
  http.get.mockResolvedValue({ data: [key] });
});

describe("ApiKeysSettings rename", () => {
  it("renames a key inline", async () => {
    http.patch.mockResolvedValue({ data: { ...key, label: "Personal" } });
    renderSettings();
    fireEvent.click(await screen.findByRole("button", { name: "Rename Work" }));
    const input = screen.getByLabelText("Key label");
    expect(input).toHaveValue("Work");
    fireEvent.change(input, { target: { value: " Personal " } });
    http.get.mockResolvedValue({ data: [{ ...key, label: "Personal" }] });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(http.patch).toHaveBeenCalledWith("/api/keys/k1/", { label: "Personal" }));
    expect(await screen.findByText("Personal")).toBeInTheDocument();
    expect(screen.queryByLabelText("Key label")).not.toBeInTheDocument();
  });

  it("cancels without saving", async () => {
    renderSettings();
    fireEvent.click(await screen.findByRole("button", { name: "Rename Work" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(http.patch).not.toHaveBeenCalled();
    expect(screen.getByText("Work")).toBeInTheDocument();
  });

  it("shows the backend label error", async () => {
    const headers = new AxiosHeaders();
    http.patch.mockRejectedValue(
      new AxiosError("Bad", "ERR_BAD_REQUEST", { headers }, null, {
        status: 400,
        statusText: "",
        headers,
        config: { headers },
        data: { label: ["Ensure this field has no more than 255 characters."] },
      })
    );
    renderSettings();
    fireEvent.click(await screen.findByRole("button", { name: "Rename Work" }));
    fireEvent.change(screen.getByLabelText("Key label"), { target: { value: "Other" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    const row = screen.getByRole("listitem");
    expect(await within(row).findByText(/no more than 255/)).toBeInTheDocument();
  });

  it("shows every key the server returns (no client-side filtering)", async () => {
    http.get.mockResolvedValue({ data: [key, { ...key, id: "k2", label: "Spare", state: "pending" }] });
    renderSettings();
    expect(await screen.findByText("Spare")).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
  });
});
