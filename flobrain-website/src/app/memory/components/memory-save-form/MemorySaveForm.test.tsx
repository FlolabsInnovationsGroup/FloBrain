import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemorySaveForm } from "./index";

const saveMemory = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  saveMemory,
}));

beforeEach(() => {
  saveMemory.mockReset();
});

function renderForm() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemorySaveForm />
    </QueryClientProvider>
  );
}

describe("MemorySaveForm", { timeout: 30000 }, () => {
  it("requires content, then saves", async () => {
    saveMemory.mockResolvedValue({ status: "saved", deduplicated: false, node_id: "n1" });
    renderForm();
    fireEvent.click(screen.getByRole("button", { name: "Add memory" }));
    fireEvent.click(screen.getByRole("button", { name: "Save memory" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Write something to remember.");
    expect(saveMemory).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Memory content"), { target: { value: "Team sync is on Mondays" } });
    fireEvent.change(screen.getByLabelText("Memory type"), { target: { value: "summary" } });
    fireEvent.click(screen.getByRole("button", { name: "Save memory" }));
    expect(await screen.findByText("Memory saved.")).toBeInTheDocument();
    await waitFor(() =>
      expect(saveMemory).toHaveBeenCalledWith({ content: "Team sync is on Mondays", name: "", memory_type: "summary" })
    );
  });
});
