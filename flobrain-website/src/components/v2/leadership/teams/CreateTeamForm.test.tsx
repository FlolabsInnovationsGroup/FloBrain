import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { usePathname, useRouter } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CreateTeamPage from "@/app/(v2)/leadership/teams/new/page";
import CreateTeamForm, { toCreateTeamPayload } from "./CreateTeamForm";
import { renderWithProviders } from "@/test/render";
import { PageStructure } from "@/components/v2/PageStructure";
import { createTeam, type TeamDetailApi } from "@/lib/api/teams";
import { fetchUserDirectory, type DirectoryQuery } from "@/lib/api/users";

vi.mock("@/lib/api/teams", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/teams")>();
  return { ...actual, createTeam: vi.fn() };
});
vi.mock("@/lib/api/users", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/users")>();
  return { ...actual, fetchUserDirectory: vi.fn() };
});

const PEOPLE = [
  "Amara Okafor",
  "Ben Lewis",
  "Ceren Yilmaz",
  "Daniel Park",
  "Elena Rossi",
  "Farah Haddad",
  "Hana Sato",
  "Jonas Weber",
  "Maria Lopez",
  "Nikhil Rao",
  "Ofon Udo",
  "Priya Shah",
  "Sam Taylor",
  "Zoe Martin",
].map((name, index) => ({
  id: `u-${index + 1}`,
  name,
  handle: name.toLowerCase().replace(" ", "."),
  initials: name.slice(0, 2),
  online: false,
  email: `${index + 1}@example.com`,
  designation: "",
  specialization: "",
  notion_role: "",
  teams: [],
}));

/** Server-side search, like GET /api/users/?search=. */
function directory(query: DirectoryQuery = {}) {
  const needle = query.search?.toLowerCase() ?? "";
  const results = PEOPLE.filter((p) => p.name.toLowerCase().includes(needle));
  return Promise.resolve({
    results,
    pagination: {
      count: results.length,
      page: 1,
      page_size: 50,
      total_pages: 1,
      has_next: false,
      has_previous: false,
    },
  });
}

const push = vi.fn();

function render(ui: React.ReactElement) {
  return renderWithProviders(ui);
}

async function renderForm() {
  render(<CreateTeamForm />);
  await waitFor(() =>
    expect(within(screen.getByLabelText("Assign leadership")).getAllByRole("option")).toHaveLength(
      PEOPLE.length + 1
    )
  );
}

async function optionNames() {
  const listbox = screen.getByRole("listbox");
  return within(listbox)
    .queryAllByRole("option")
    .map((option) => option.textContent);
}

function field(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

function submit() {
  fireEvent.click(screen.getByRole("button", { name: "Create Team" }));
}

function membersInput() {
  return screen.getByRole("combobox", { name: "Add members" });
}

function renderRoute() {
  return renderWithProviders(
    <PageStructure>
      <CreateTeamPage />
    </PageStructure>
  );
}

beforeEach(() => {
  vi.mocked(usePathname).mockReturnValue("/leadership/teams/new");
  vi.mocked(fetchUserDirectory).mockImplementation(directory);
  vi.mocked(createTeam).mockReset();
  push.mockReset();
  vi.mocked(useRouter).mockReturnValue({
    push,
    back: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
    bfcacheId: "test",
  });
});

describe("Create Team page in the V2 shell", () => {
  it("renders every form field inside the shared content slot", () => {
    renderRoute();

    const content = document.querySelector<HTMLElement>("[data-slot='content']")!;
    expect(content.querySelector(".fb-v2-create-team form")).toBeInTheDocument();
    expect(
      within(content).getByRole("heading", { level: 2, name: "Create Team" })
    ).toBeInTheDocument();
    for (const label of [
      "Team name",
      "Department",
      "Description - optional",
      "Assign leadership",
      "Assign co-lead",
    ]) {
      expect(within(content).getByLabelText(label)).toBeInTheDocument();
    }
    expect(membersInput()).toBeInTheDocument();
    expect(within(content).getByRole("button", { name: "Create Team" })).toHaveAttribute(
      "type",
      "submit"
    );
  });

  it("does not duplicate the shell's containers, heading or create links", () => {
    renderRoute();

    expect(document.querySelectorAll("main")).toHaveLength(0);
    expect(document.querySelectorAll(".fb-v2-content")).toHaveLength(1);
    expect(document.querySelector(".fb-v2-preview")).not.toBeInTheDocument();
    expect(document.querySelector(".fb-v2-lead-panel")).not.toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Create Team");
    expect(screen.getAllByRole("link", { name: "Create Team" })).toHaveLength(1);
    expect(screen.getAllByRole("navigation", { name: "Leadership" })).toHaveLength(1);
    expect(screen.getAllByRole("banner")).toHaveLength(1);
    expect(screen.getByRole("banner")).toHaveClass("fb-v2-topbar");
  });

  it("keeps Leadership, Teams and Create Team selected without search", () => {
    renderRoute();

    expect(screen.getByRole("link", { name: "LEAD CONTROLS" })).toHaveAttribute(
      "aria-current",
      "page"
    );
    expect(screen.getByRole("link", { name: "TEAMS" })).toHaveAttribute("aria-current", "page");
    const createTeam = screen.getByRole("link", { name: "Create Team" });
    expect(createTeam).toHaveAttribute("href", "/leadership/teams/new");
    expect(createTeam).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Create Project" })).not.toHaveAttribute(
      "aria-current"
    );
    expect(screen.queryByRole("searchbox")).not.toBeInTheDocument();
  });

  it("returns to the Leadership Dashboard on Cancel", () => {
    renderRoute();

    expect(screen.getByRole("link", { name: "Cancel" })).toHaveAttribute(
      "href",
      "/leadership/dashboard"
    );
  });
});

describe("Create Team form", () => {
  it("renders exactly one chevron inside each dropdown", async () => {
    await renderForm();
    for (const label of ["Assign leadership", "Assign co-lead"]) {
      const wrapper = screen.getByLabelText(label).parentElement!;
      expect(wrapper).toHaveClass("fb-v2-select");
      expect(wrapper.querySelectorAll("svg")).toHaveLength(1);
    }
    const members = membersInput().parentElement!;
    expect(members.querySelectorAll("svg")).toHaveLength(1);
  });

  it("lists people from the directory as lead and co-lead options", async () => {
    await renderForm();
    for (const label of ["Assign leadership", "Assign co-lead"]) {
      const options = within(screen.getByLabelText(label)).getAllByRole("option");
      expect(options).toHaveLength(PEOPLE.length + 1);
      expect(options[0]).toHaveValue("");
    }
  });

  it("shows required errors, focuses the first one and clears errors on edit", async () => {
    await renderForm();
    submit();
    expect(screen.getByText("Enter a team name.")).toBeInTheDocument();
    expect(screen.getByText("Enter a department.")).toBeInTheDocument();
    expect(screen.getByText("Choose a team lead.")).toBeInTheDocument();
    expect(screen.getByLabelText("Team name")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText("Team name")).toHaveAttribute("aria-describedby", "team-name-error");
    expect(screen.getByLabelText("Team name")).toHaveFocus();
    expect(screen.getByLabelText("Description - optional")).not.toHaveAttribute("aria-invalid");
    expect(screen.getByLabelText("Assign co-lead")).not.toHaveAttribute("aria-invalid");

    field("Team name", "   ");
    expect(screen.queryByText("Enter a team name.")).not.toBeInTheDocument();
    submit();
    expect(screen.getByText("Enter a team name.")).toBeInTheDocument();
    expect(createTeam).not.toHaveBeenCalled();
  });

  it("focuses the first invalid field when earlier fields are valid", async () => {
    await renderForm();
    field("Team name", "Wearables");
    submit();
    expect(screen.getByLabelText("Department")).toHaveFocus();
  });

  it("rejects the same person as lead and co-lead", async () => {
    await renderForm();
    field("Team name", "Wearables");
    field("Department", "Engineering");
    field("Assign leadership", "u-9");
    field("Assign co-lead", "u-9");
    submit();
    expect(screen.getByText(/co-lead must be a different person/)).toBeInTheDocument();
    expect(screen.getByLabelText("Assign co-lead")).toHaveFocus();
    expect(createTeam).not.toHaveBeenCalled();
  });

  it("searches the directory, selects and removes members", async () => {
    await renderForm();
    fireEvent.change(membersInput(), { target: { value: "mar" } });
    await waitFor(async () =>
      expect(await optionNames()).toEqual(["Amara Okafor", "Maria Lopez", "Zoe Martin"]),
      { timeout: 3000 }
    );
    expect(fetchUserDirectory).toHaveBeenCalledWith(expect.objectContaining({ search: "mar" }));

    const listbox = screen.getByRole("listbox", { name: "Add members" });
    fireEvent.click(within(listbox).getByRole("option", { name: "Maria Lopez" }));
    fireEvent.keyDown(membersInput(), { key: "ArrowDown" });
    fireEvent.keyDown(membersInput(), { key: "ArrowDown" });
    fireEvent.keyDown(membersInput(), { key: "Enter" });
    const selected = screen.getByRole("list", { name: "Selected members" });
    expect(within(selected).getByText("Maria Lopez")).toBeInTheDocument();
    expect(within(selected).getByText("Zoe Martin")).toBeInTheDocument();

    // Chips stay when a new search replaces the results.
    fireEvent.change(membersInput(), { target: { value: "ben" } });
    await waitFor(async () => expect(await optionNames()).toEqual(["Ben Lewis"]), { timeout: 3000 });
    expect(within(selected).getByText("Maria Lopez")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Remove Maria Lopez" }));
    expect(within(selected).queryByText("Maria Lopez")).not.toBeInTheDocument();

    fireEvent.keyDown(membersInput(), { key: "Escape" });
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("filters the results by first letter and toggles off", async () => {
    await renderForm();
    const letter = (name: string) => screen.getByRole("button", { name });

    fireEvent.click(letter("M"));
    expect(await optionNames()).toEqual(["Maria Lopez"]);
    fireEvent.click(letter("S"));
    expect(letter("M")).toHaveAttribute("aria-pressed", "false");
    expect(await optionNames()).toEqual(["Sam Taylor"]);
    fireEvent.click(letter("S"));
    expect(letter("S")).toHaveAttribute("aria-pressed", "false");
    expect((await optionNames()).length).toBe(PEOPLE.length);
  });

  it("closes a list opened from a letter with Escape or by leaving the field", async () => {
    await renderForm();
    const letterM = screen.getByRole("button", { name: "M" });

    letterM.focus();
    fireEvent.click(letterM);
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    fireEvent.keyDown(letterM, { key: "Escape" });
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    fireEvent.click(letterM);
    fireEvent.blur(letterM, { relatedTarget: screen.getByLabelText("Team name") });
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    fireEvent.click(letterM);
    fireEvent.blur(letterM, { relatedTarget: membersInput() });
    expect(screen.getByRole("listbox")).toBeInTheDocument();
  });

  it("creates the team in one request and opens it", async () => {
    vi.mocked(createTeam).mockResolvedValue({ id: 42 } as TeamDetailApi);
    await renderForm();
    field("Team name", "  Wearables ");
    field("Department", "Engineering");
    field("Description - optional", "Builds the app");
    field("Assign leadership", "u-9");
    fireEvent.change(membersInput(), { target: { value: "Ben" } });
    await waitFor(async () => expect(await optionNames()).toEqual(["Ben Lewis"]), { timeout: 3000 });
    fireEvent.keyDown(membersInput(), { key: "Enter" });
    submit();

    await waitFor(() => expect(push).toHaveBeenCalledWith("/leadership/teams/42"));
    expect(vi.mocked(createTeam).mock.calls[0][0]).toEqual({
      name: "Wearables",
      department: "Engineering",
      description: "Builds the app",
      lead_id: "u-9",
      co_lead_id: null,
      member_ids: ["u-2"],
    });
  });

  it("shows the server's reason when creating fails", async () => {
    const { AxiosError, AxiosHeaders } = await import("axios");
    const headers = new AxiosHeaders();
    vi.mocked(createTeam).mockRejectedValue(
      new AxiosError("Bad", "ERR_BAD_REQUEST", { headers }, null, {
        status: 400,
        statusText: "",
        data: { name: ["Ensure this field has no more than 255 characters."] },
        headers,
        config: { headers },
      })
    );
    await renderForm();
    field("Team name", "Wearables");
    field("Department", "Engineering");
    field("Assign leadership", "u-9");
    submit();
    expect(await screen.findByRole("alert")).toHaveTextContent("no more than 255 characters");
    expect(push).not.toHaveBeenCalled();
  });

  it("builds the payload without empty optional fields", () => {
    expect(
      toCreateTeamPayload({
        name: " A ",
        department: " B ",
        description: "  ",
        leadId: "",
        coLeadId: "",
        members: [],
      })
    ).toEqual({ name: "A", department: "B", lead_id: null, co_lead_id: null, member_ids: [] });
  });
});
