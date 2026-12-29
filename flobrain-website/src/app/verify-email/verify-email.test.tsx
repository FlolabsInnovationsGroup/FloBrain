import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const push = vi.fn();
let params = new URLSearchParams();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace: vi.fn(), back: vi.fn(), prefetch: vi.fn(), bfcacheId: "test" }),
  useSearchParams: () => params,
}));

// The logo is a static SVG import, which has no size in the test environment.
vi.mock("next/image", () => ({
  default: ({ alt }: { alt: string }) => <span role="img" aria-label={alt} />,
}));

const verifyEmail = vi.fn();
const verifyEmailCode = vi.fn();
const resendVerificationEmail = vi.fn();
vi.mock("@/lib/api", () => ({
  api: {
    verifyEmail: (t: string) => verifyEmail(t),
    verifyEmailCode: (c: string) => verifyEmailCode(c),
    resendVerificationEmail: () => resendVerificationEmail(),
  },
}));
vi.mock("next/link", () => ({
  default: ({ children, href }: { children: React.ReactNode; href: string }) => <a href={href}>{children}</a>,
}));
vi.mock("@/lib/api/settings", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/settings")>();
  return {
    ...actual,
    fetchProfile: vi.fn().mockResolvedValue({
      id: "u1", fullName: "Pat", email: "pat@example.com", designation: "", specialization: "",
      roles: [], is_admin: false, is_team_lead: false, lead_team_ids: [], email_verified: false,
    }),
  };
});

import { renderWithProviders as render } from "@/test/render";
import VerifyEmailPage from "./page";

describe("verify email page", () => {
  beforeEach(() => {
    verifyEmail.mockReset();
    verifyEmailCode.mockReset();
    resendVerificationEmail.mockReset();
    push.mockReset();
    localStorage.clear();
  });

  it("sends the token once and shows success", async () => {
    params = new URLSearchParams("token=abc.def");
    verifyEmail.mockResolvedValue({ data: { message: "ok", email_verified: true } });
    render(<VerifyEmailPage />);
    expect(await screen.findByText("Your email is confirmed")).toBeInTheDocument();
    expect(verifyEmail).toHaveBeenCalledTimes(1);
    expect(verifyEmail).toHaveBeenCalledWith("abc.def");
  });

  it("shows the backend message when the link is bad", async () => {
    params = new URLSearchParams("token=bad");
    verifyEmail.mockResolvedValue({ error: "This confirmation link is invalid or has expired.", status: 400 });
    render(<VerifyEmailPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("invalid or has expired");
  });

  it("without a link asks a signed-out user to sign in first", async () => {
    params = new URLSearchParams();
    render(<VerifyEmailPage />);
    expect(await screen.findByText("Sign in to confirm your email")).toBeInTheDocument();
    expect(verifyEmail).not.toHaveBeenCalled();
  });

  it("a signed-in user confirms with the emailed code", async () => {
    params = new URLSearchParams();
    localStorage.setItem("flobrain_access_token", "token");
    verifyEmailCode.mockResolvedValue({ data: { message: "ok", email_verified: true }, status: 200 });
    render(<VerifyEmailPage />);
    expect(await screen.findByText("pat@example.com")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("6-digit code"), { target: { value: "123456" } });
    fireEvent.click(screen.getByRole("button", { name: "Confirm email" }));
    expect(await screen.findByText("Your email is confirmed")).toBeInTheDocument();
    expect(verifyEmailCode).toHaveBeenCalledWith("123456");
    expect(verifyEmail).not.toHaveBeenCalled();
  });

  it("shows the backend message for a wrong code", async () => {
    params = new URLSearchParams();
    localStorage.setItem("flobrain_access_token", "token");
    verifyEmailCode.mockResolvedValue({ error: "This code is wrong or has expired.", status: 400 });
    render(<VerifyEmailPage />);
    fireEvent.change(await screen.findByLabelText("6-digit code"), { target: { value: "000000" } });
    fireEvent.click(screen.getByRole("button", { name: "Confirm email" }));
    expect(await screen.findByText("This code is wrong or has expired.")).toBeInTheDocument();
  });

  it("starts the countdown the backend asks for when resending too soon", async () => {
    params = new URLSearchParams();
    localStorage.setItem("flobrain_access_token", "token");
    resendVerificationEmail.mockResolvedValue({
      error: "Please wait 42 seconds before asking for another code.",
      status: 429,
    });
    render(<VerifyEmailPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Send a new code" }));
    expect(await screen.findByRole("button", { name: /Send a new code in 4[12]s/ })).toBeDisabled();
  });
});
