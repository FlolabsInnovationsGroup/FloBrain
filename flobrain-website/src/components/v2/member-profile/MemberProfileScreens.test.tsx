import { fireEvent, render, screen, within } from "@testing-library/react";
import { usePathname, useRouter } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PageStructure } from "@/components/v2/PageStructure";
import { renderWithProviders } from "@/test/render";
import { EditProfileScreen } from "./EditProfileScreen";
import { MemberProfileScreen } from "./MemberProfileScreen";
import {
  MY_PROFILE_DATA,
  PROFILE_SAVE_ERROR_MESSAGE,
  PROFILE_UPDATED_TOAST,
  getTeamDirectoryMember,
} from "./mockData";
import { TeamDirectoryScreen } from "./TeamDirectoryScreen";

const push = vi.fn();

function mockRouter() {
  vi.mocked(useRouter).mockReturnValue({
    push,
    replace: vi.fn(),
    back: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
    prefetch: vi.fn(),
  } as unknown as ReturnType<typeof useRouter>);
}

describe("My Profile view", () => {
  beforeEach(() => {
    push.mockReset();
    mockRouter();
  });

  it("renders the profile header, basic information, role and teams, and callout", () => {
    render(<MemberProfileScreen profile={MY_PROFILE_DATA} />);

    expect(screen.getByRole("heading", { level: 1, name: "Alex Morgan" })).toBeInTheDocument();
    expect(screen.getByText("Product Designer · Intern · Joined Sep 8, 2026")).toBeInTheDocument();
    expect(screen.getByText("Online")).toBeInTheDocument();
    expect(screen.getByText("Active member")).toBeInTheDocument();
    expect(screen.getByText("Set by your team lead or an admin")).toBeInTheDocument();

    const breadcrumb = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(within(breadcrumb).getByRole("link", { name: "Settings" })).toHaveAttribute(
      "href",
      "/settings"
    );
    expect(within(breadcrumb).getByText("My profile")).toHaveAttribute("aria-current", "page");

    const basic = screen.getByRole("region", { name: "Basic information" });
    for (const [label, value] of [
      ["Full name", "Alex Morgan"],
      ["Display name", "Alex"],
      ["Email", "alex.morgan@example.com"],
      ["Phone", "+1 555 010 2030"],
      ["Time zone", "GMT+1 · 11:52 AM local"],
      [
        "Bio",
        "Product designer on FloBrain Portal. Focused on onboarding and profile flows. Ask me about Figma components.",
      ],
    ]) {
      const term = within(basic).getByText(label, { selector: "dt" });
      expect(term.nextElementSibling).toHaveTextContent(value);
    }

    const role = screen.getByRole("region", { name: "Role and teams" });
    expect(within(role).getByText("Product Designer")).toBeInTheDocument();
    expect(within(role).getByText("Member")).toBeInTheDocument();
    expect(within(role).getByText("Assigned teams")).toBeInTheDocument();
    expect(within(role).getByRole("list", { name: "Assigned teams" }).children).toHaveLength(2);
    expect(within(role).getByText("Product Design")).toBeInTheDocument();
    expect(within(role).getByText("Team lead: Jordan Reyes")).toBeInTheDocument();
    expect(within(role).getByText("FloBrain Portal · Primary")).toBeInTheDocument();
    expect(within(role).getByText("UX Research")).toBeInTheDocument();
    expect(within(role).getByText("Team lead: Sam Patel")).toBeInTheDocument();
    expect(within(role).getByText("FloHealth Buddy")).toBeInTheDocument();
    expect(
      within(role).getByText("Role and teams are set by a team lead or an admin.")
    ).toBeInTheDocument();

    expect(
      screen.getByText(/shows if you're around right now \(Online, Away, Leave\)/)
    ).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Edit profile" }));
    expect(push).toHaveBeenCalledWith("/my-profile/edit");
  });

  it("shows the updated toast when the profile was just saved", () => {
    render(<MemberProfileScreen profile={MY_PROFILE_DATA} showUpdatedToast />);

    const toast = screen.getByRole("status");
    expect(toast).toHaveTextContent(PROFILE_UPDATED_TOAST.title);
    expect(toast).toHaveTextContent(PROFILE_UPDATED_TOAST.description);
  });
});

describe("Edit Profile", () => {
  beforeEach(() => {
    push.mockReset();
    mockRouter();
  });

  function getDisplayNameInput() {
    return screen.getByLabelText("Display name") as HTMLInputElement;
  }

  function getPhoneInput() {
    return screen.getByLabelText("Phone") as HTMLInputElement;
  }

  it("renders editable fields, the read-only panel, and the bio counter", () => {
    render(<EditProfileScreen profile={MY_PROFILE_DATA} />);

    expect(screen.getByRole("heading", { level: 1, name: "Alex Morgan" })).toBeInTheDocument();
    expect(screen.getByText("Cancel")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save changes" })).toBeInTheDocument();
    expect(screen.getByLabelText("Display name")).toHaveValue("Alex");
    expect(screen.getByLabelText("Phone")).toHaveValue("+1 555 010 2030");
    expect(screen.getByLabelText("Bio")).toHaveValue(MY_PROFILE_DATA.bio);
    expect(screen.getByText("108 / 280")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Upload new photo" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Remove" })).toBeInTheDocument();
    expect(screen.getByText("JPG or PNG, up to 5 MB")).toBeInTheDocument();

    const readonly = screen.getByRole("region", { name: "Read only" });
    expect(within(readonly).getByText("Alex Morgan")).toBeInTheDocument();
    expect(within(readonly).getByText("alex.morgan@example.com")).toBeInTheDocument();
    expect(within(readonly).getByText("Product Designer")).toBeInTheDocument();
    expect(within(readonly).getByText("Product Design, UX Research")).toBeInTheDocument();
    expect(within(readonly).getAllByText("Managed by your team lead or an admin")).toHaveLength(4);

    fireEvent.change(screen.getByLabelText("Bio"), { target: { value: "Hello" } });
    expect(screen.getByText("5 / 280")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(push).toHaveBeenCalledWith("/my-profile");
  });

  it("shows validation errors for an empty display name and incomplete phone", () => {
    render(<EditProfileScreen profile={MY_PROFILE_DATA} />);

    fireEvent.change(getDisplayNameInput(), { target: { value: "" } });
    fireEvent.change(getPhoneInput(), { target: { value: "+1 555 010" } });
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));

    const validationBanner = screen
      .getByText("Check the 2 fields marked below. Your changes haven't been saved yet.")
      .closest("[role='alert']");
    expect(validationBanner).toBeInTheDocument();
    expect(screen.getByText("Display name can't be empty.")).toBeInTheDocument();
    expect(
      screen.getByText("Enter a full phone number with country code, like +1 555 010 2030.")
    ).toBeInTheDocument();
    expect(getDisplayNameInput()).toHaveAttribute("aria-invalid", "true");
    expect(getPhoneInput()).toHaveAttribute("aria-invalid", "true");
    expect(push).not.toHaveBeenCalled();

    fireEvent.change(getDisplayNameInput(), { target: { value: "Alex" } });
    expect(screen.queryByText("Display name can't be empty.")).not.toBeInTheDocument();
    expect(screen.getByText(/Check the 1 field marked below/)).toBeInTheDocument();

    fireEvent.change(getPhoneInput(), { target: { value: "+1 555 010 2030" } });
    expect(screen.queryByText(/Check the 1 field marked below/)).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("keeps edits after a save failure and navigates to the updated profile on retry", () => {
    render(<EditProfileScreen profile={MY_PROFILE_DATA} />);

    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));

    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(PROFILE_SAVE_ERROR_MESSAGE);
    expect(push).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(push).toHaveBeenCalledWith("/my-profile?updated=1");
  });
});

describe("Team Directory member profile", () => {
  const member = getTeamDirectoryMember("alex-morgan")!;

  beforeEach(() => {
    push.mockReset();
    mockRouter();
  });

  it("renders the active member with alert controls and membership select", () => {
    render(<TeamDirectoryScreen member={member} />);

    expect(screen.getByRole("heading", { level: 1, name: "Alex Morgan" })).toBeInTheDocument();
    expect(screen.getByText("Away")).toBeInTheDocument();
    expect(screen.getByText("Active member")).toBeInTheDocument();
    expect(screen.getByLabelText("Change membership")).toHaveValue("active");
    expect(screen.getByText("Team leads and admins only")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Message" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Assign task" })).toBeEnabled();
    expect(screen.queryByText(/is inactive since/)).not.toBeInTheDocument();
    expect(screen.queryByText("Not available for inactive members")).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Change membership"), {
      target: { value: "inactive" },
    });

    expect(screen.getByText("Alex is inactive since Dec 1, 2026 (Graduated).")).toBeInTheDocument();
    expect(screen.getByText("Not shown")).toBeInTheDocument();
    expect(screen.getByText("Hidden while membership is inactive")).toBeInTheDocument();
    expect(screen.getByText("Inactive · Graduated")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Message" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Assign task" })).toBeDisabled();
    expect(screen.getByText("Not available for inactive members")).toBeInTheDocument();
    expect(screen.getByLabelText("Change membership")).toHaveValue("inactive");
  });

  it("starts in the inactive state when requested", () => {
    render(<TeamDirectoryScreen member={member} initialMembership="inactive" />);

    expect(screen.getByText("Inactive · Graduated")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Message" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Assign task" })).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Change membership"), {
      target: { value: "active" },
    });

    expect(screen.getByText("Active member")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Message" })).toBeEnabled();
    expect(screen.queryByText(/is inactive since/)).not.toBeInTheDocument();
  });

  it("returns undefined for an unknown directory member", () => {
    expect(getTeamDirectoryMember("unknown-member")).toBeUndefined();
  });
});

describe("Member profile shell integration", () => {
  beforeEach(() => {
    push.mockReset();
    mockRouter();
  });

  it("labels the workspace tab and page region for My Profile", () => {
    vi.mocked(usePathname).mockReturnValue("/my-profile");
    renderWithProviders(
      <PageStructure>
        <MemberProfileScreen profile={MY_PROFILE_DATA} />
      </PageStructure>
    );

    expect(document.querySelector(".fb-v2-workspace-tab")).toHaveTextContent("My Profile");
    expect(screen.getByRole("region", { name: "My Profile" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Leadership" })).not.toBeInTheDocument();
  });

  it("labels the workspace tab and page region for Team Directory", () => {
    vi.mocked(usePathname).mockReturnValue("/team-directory/alex-morgan");
    renderWithProviders(
      <PageStructure>
        <TeamDirectoryScreen member={getTeamDirectoryMember("alex-morgan")!} />
      </PageStructure>
    );

    expect(document.querySelector(".fb-v2-workspace-tab")).toHaveTextContent("Team Directory");
    expect(screen.getByRole("region", { name: "Team Directory" })).toBeInTheDocument();
  });
});
