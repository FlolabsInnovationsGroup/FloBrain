import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { filterMockFiles, findMockDuplicates } from "@/lib/vault-api";
import { VAULT_MOCK_FILES } from "@/lib/vault-mock";
import { EMPTY_DRAFT } from "./VaultUpload";
import { EMPTY_FILTERS } from "./vault-format";
import { VaultScreen, type VaultPreview } from "./VaultScreen";

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }) }));

function renderVault(preview: VaultPreview = null) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <VaultScreen preview={preview} />
    </QueryClientProvider>
  );
}

describe("vault mock service", () => {
  it("matches the AI query on any term and applies every filter", () => {
    const results = filterMockFiles(VAULT_MOCK_FILES, {
      ...EMPTY_FILTERS,
      query: "MoodChanger and FloBrain wireframes",
      fileType: "Figma",
      team: "UX/UI",
    });
    expect(results.length).toBeGreaterThan(0);
    expect(results.every((file) => file.file_type === "Figma" && file.team === "UX/UI")).toBe(true);
  });

  it("finds similar files in the same project only", () => {
    const matches = findMockDuplicates(VAULT_MOCK_FILES, {
      ...EMPTY_DRAFT,
      fileName: "Design System Audit v2",
      project: "FloBrain",
    });
    expect(matches[0]?.title).toBe("Design System Audit");
    expect(matches.every((file) => file.project === "FloBrain")).toBe(true);
  });
});

describe("VaultScreen", () => {
  it("shows recent files, then search results with expandable details", async () => {
    renderVault();
    expect(await screen.findByText("Wearables Page Wireframe")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("File type"), { target: { value: "XLSX" } });
    expect(await screen.findByText("No files match your search.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));

    fireEvent.change(screen.getByLabelText("Ask FloVault.ai"), { target: { value: "wireframes" } });
    fireEvent.click(within(screen.getByRole("search")).getByRole("button", { name: "Search" }));
    const toggle = (await screen.findAllByRole("button", { name: /Show details for/ }))[0];
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Removal restricted to leadership")).toBeInTheDocument();
  });

  it("asks for the required upload fields", async () => {
    renderVault();
    fireEvent.click(screen.getByRole("button", { name: /Start a new upload/ }));
    fireEvent.click(screen.getByRole("button", { name: "Request Approval" }));
    expect(screen.getByLabelText("File name")).toHaveAttribute("aria-invalid", "true");
    expect(
      screen.getByText("Add a file name, project, team and version to save.")
    ).toBeInTheDocument();
  });

  it("renders the error and empty previews", async () => {
    const { unmount } = renderVault("error");
    expect(screen.getByRole("alert")).toHaveTextContent("We couldn't load the vault.");
    unmount();
    renderVault("empty");
    await waitFor(() => expect(screen.getByText("The vault is empty.")).toBeInTheDocument());
  });
});
