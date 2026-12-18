import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { VAULT_MOCK_FILES, VAULT_MOCK_FILTERS, mockVersions } from "@/lib/vault-mock";
import type { VaultFileApi, VaultSearchParams } from "@/types/vault";
import { VaultScreen, type VaultPreview } from "./VaultScreen";

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }) }));

// The page talks to the real service layer; only its HTTP-backed functions are
// faked here, over the fixture files in vault-mock.ts.
const fake = vi.hoisted(() => ({
  downloadVaultFile: vi.fn(),
  deleteVaultFile: vi.fn(),
  reviewVaultUpload: vi.fn(),
}));

vi.mock("@/lib/vault-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/vault-api")>();
  const files = () => VAULT_MOCK_FILES.filter((file) => file.status !== "pending");
  const matches = (file: VaultFileApi, params: VaultSearchParams) => {
    const text = [file.title, file.file_name, file.description, ...file.tags, ...file.keywords].join(" ").toLowerCase();
    const terms = params.query.toLowerCase().split(/\s+/).filter(Boolean);
    if (terms.length && !terms.some((term) => text.includes(term.replace(/s$/, "")))) return false;
    if (params.fileType && file.file_type !== params.fileType) return false;
    return true;
  };
  return {
    ...actual,
    fetchRecentVaultFiles: async () => files().map(actual.mapVaultFile),
    searchVaultFiles: async (params: VaultSearchParams) =>
      files().filter((file) => matches(file, params)).map(actual.mapVaultFile),
    fetchVaultFilterOptions: async () => ({
      fileTypes: VAULT_MOCK_FILTERS.file_types,
      teams: VAULT_MOCK_FILTERS.teams,
      projects: VAULT_MOCK_FILTERS.projects,
      versions: VAULT_MOCK_FILTERS.versions,
      statuses: VAULT_MOCK_FILTERS.statuses,
    }),
    fetchVaultFile: async (id: string) => {
      const file = VAULT_MOCK_FILES.find((item) => item.id === id)!;
      return {
        file: { ...actual.mapVaultFile(file), canRemove: true, downloadUrl: `/api/vault/files/${id}/download/` },
        versions: mockVersions(file).map((v) => ({
          version: v.version,
          status: v.status,
          updatedBy: v.updated_by,
          updatedAt: v.updated_at,
          changeNote: v.change_note,
        })),
        related: files().filter((item) => item.project === file.project && item.id !== id).slice(0, 2).map(actual.mapVaultFile),
      };
    },
    fetchVaultApprovals: async () => ({
      canReview: true,
      files: VAULT_MOCK_FILES.filter((file) => file.status === "pending").map(actual.mapVaultFile),
    }),
    reviewVaultUpload: fake.reviewVaultUpload,
    downloadVaultFile: fake.downloadVaultFile,
    deleteVaultFile: fake.deleteVaultFile,
  };
});

beforeEach(() => {
  vi.clearAllMocks();
  fake.reviewVaultUpload.mockResolvedValue(undefined);
  fake.downloadVaultFile.mockResolvedValue(undefined);
  fake.deleteVaultFile.mockResolvedValue(undefined);
});

function renderVault(preview: VaultPreview = null) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <VaultScreen preview={preview} />
    </QueryClientProvider>
  );
}

describe("VaultScreen", { timeout: 30000 }, () => {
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

  it("opens a file page with version history and related files", async () => {
    renderVault();
    fireEvent.click(await screen.findByRole("button", { name: "Intern Dashboard Prototype" }));
    expect(
      await screen.findByRole("heading", { name: "Intern Dashboard Prototype.fig" })
    ).toBeInTheDocument();
    expect(screen.getByText("Up to date. This is the approved copy.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Version history" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Related files" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Back to FloVault" }));
    expect(await screen.findByText("Wearables Page Wireframe")).toBeInTheDocument();
  });

  it("lets a lead approve or send back an upload", async () => {
    renderVault();
    fireEvent.click(await screen.findByRole("button", { name: /^Approvals/ }));
    expect(await screen.findByText("User Research Findings.pdf")).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button", { name: "Request changes" })[0]);
    const send = screen.getByRole("button", { name: "Send back" });
    expect(send).toBeDisabled();
    fireEvent.change(screen.getByLabelText("What needs to change?"), {
      target: { value: "Add the interview dates." },
    });
    fireEvent.click(send);
    expect(await screen.findByText(/was sent back to Jordan Reyes/)).toBeInTheDocument();
  });

  it("downloads through the API and removes a file after confirming", async () => {
    renderVault();
    fireEvent.click(await screen.findByRole("button", { name: "Intern Dashboard Prototype" }));
    await screen.findByRole("heading", { name: "Intern Dashboard Prototype.fig" });
    fireEvent.click(screen.getByRole("button", { name: "Download" }));
    await waitFor(() =>
      expect(fake.downloadVaultFile).toHaveBeenCalledWith(
        expect.objectContaining({ fileName: "Intern Dashboard Prototype.fig" })
      )
    );
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(fake.deleteVaultFile).not.toHaveBeenCalled();
    fireEvent.click(within(screen.getByRole("group", { name: "Confirm removal" })).getByRole("button", { name: /^Remove v/ }));
    await waitFor(() => expect(fake.deleteVaultFile).toHaveBeenCalledWith(expect.any(String)));
    expect(await screen.findByText(/was removed from the vault/)).toBeInTheDocument();
  });
});
