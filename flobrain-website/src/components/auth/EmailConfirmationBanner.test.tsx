import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/render";
import { fetchProfile, type ProfileApi } from "@/lib/api/settings";
import { EmailConfirmationBanner } from "./EmailConfirmationBanner";

vi.mock("@/lib/api/settings", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/settings")>();
  return { ...actual, fetchProfile: vi.fn() };
});

const resendVerificationEmail = vi.fn();
vi.mock("@/lib/api", () => ({
  api: { resendVerificationEmail: () => resendVerificationEmail() },
}));

function profile(emailVerified: boolean | undefined): ProfileApi {
  return {
    id: "u1",
    fullName: "Pat",
    email: "pat@example.com",
    designation: "",
    specialization: "",
    roles: [],
    is_admin: false,
    is_team_lead: false,
    lead_team_ids: [],
    email_verified: emailVerified,
  };
}

beforeEach(() => {
  localStorage.setItem("flobrain_access_token", "token");
  resendVerificationEmail.mockReset();
});

describe("EmailConfirmationBanner", () => {
  it("reminds an unconfirmed user and resends the email", async () => {
    vi.mocked(fetchProfile).mockResolvedValue(profile(false));
    resendVerificationEmail.mockResolvedValue({ data: { message: "sent" }, status: 200 });
    renderWithProviders(<EmailConfirmationBanner />);

    expect(await screen.findByText("Confirm your email to see your Notion work")).toBeInTheDocument();
    expect(screen.getByText("pat@example.com")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Send a new code" }));
    expect(await screen.findByRole("status")).toHaveTextContent("on its way");
    expect(resendVerificationEmail).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Sent" })).toBeDisabled();
  });

  it("shows the backend message when sending fails", async () => {
    vi.mocked(fetchProfile).mockResolvedValue(profile(false));
    resendVerificationEmail.mockResolvedValue({ error: "Too many requests.", status: 429 });
    renderWithProviders(<EmailConfirmationBanner />);
    fireEvent.click(await screen.findByRole("button", { name: "Send a new code" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Too many requests.");
  });

  it("can be hidden", async () => {
    vi.mocked(fetchProfile).mockResolvedValue(profile(false));
    renderWithProviders(<EmailConfirmationBanner />);
    fireEvent.click(await screen.findByRole("button", { name: "Hide this reminder" }));
    expect(screen.queryByText(/Confirm your email/)).not.toBeInTheDocument();
  });

  it.each([true, undefined])("stays hidden when email_verified is %s", async (value) => {
    vi.mocked(fetchProfile).mockResolvedValue(profile(value));
    renderWithProviders(<EmailConfirmationBanner />);
    await waitFor(() => expect(fetchProfile).toHaveBeenCalled());
    expect(screen.queryByText(/Confirm your email/)).not.toBeInTheDocument();
  });

  it("does not ask for the profile when signed out", () => {
    localStorage.clear();
    vi.mocked(fetchProfile).mockClear();
    renderWithProviders(<EmailConfirmationBanner />);
    expect(fetchProfile).not.toHaveBeenCalled();
  });
});
