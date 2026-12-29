import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), back: vi.fn(), prefetch: vi.fn() }),
}));
vi.mock("next/link", () => ({
  default: ({ children, href }: { children: React.ReactNode; href: string }) => <a href={href}>{children}</a>,
}));
vi.mock("next/image", () => ({
  default: ({ alt }: { alt: string }) => <span role="img" aria-label={alt} />,
}));

const confirmPasswordReset = vi.fn();
vi.mock("@/lib/api", () => ({
  api: { confirmPasswordReset: (t: string, p: string) => confirmPasswordReset(t, p) },
}));

import { renderWithProviders as render } from "@/test/render";
import ResetPasswordPage from "./page";

function fill(password: string, confirm = password) {
  fireEvent.change(screen.getByLabelText("New password"), { target: { value: password } });
  fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: confirm } });
  fireEvent.click(screen.getByRole("button", { name: "Reset password" }));
}

describe("Reset password", () => {
  beforeEach(() => {
    confirmPasswordReset.mockReset();
    sessionStorage.clear();
  });

  it("shows the mismatch error", () => {
    render(<ResetPasswordPage />);
    fill("Password1!", "Password2!");
    expect(screen.getByText("Passwords do not match.")).toBeInTheDocument();
    expect(screen.getByText("Strong")).toBeInTheDocument();
    expect(confirmPasswordReset).not.toHaveBeenCalled();
  });

  it("sends the token with the new password and shows success", async () => {
    sessionStorage.setItem("flobrain_reset_token", "tok");
    confirmPasswordReset.mockResolvedValue({ data: { message: "ok" }, status: 200 });
    render(<ResetPasswordPage />);
    fill("Password1!");
    expect(await screen.findByRole("heading", { name: "Your password has been reset" })).toBeInTheDocument();
    expect(confirmPasswordReset).toHaveBeenCalledWith("tok", "Password1!");
    expect(sessionStorage.getItem("flobrain_reset_token")).toBeNull();
  });

  it("without a verified code it sends the user back for one", () => {
    render(<ResetPasswordPage />);
    fill("Password1!");
    expect(screen.getByText("Your reset session has expired. Ask for a new code.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Get a new code" })).toHaveAttribute("href", "/forgot-password");
    expect(confirmPasswordReset).not.toHaveBeenCalled();
  });

  it("shows the backend's password error", async () => {
    sessionStorage.setItem("flobrain_reset_token", "tok");
    confirmPasswordReset.mockResolvedValue({ error: "This password is too common.", status: 400 });
    render(<ResetPasswordPage />);
    fill("Password1!");
    await waitFor(() => expect(screen.getByText("This password is too common.")).toBeInTheDocument());
  });
});
