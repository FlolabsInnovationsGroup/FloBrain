import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const push = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace: vi.fn(), back: vi.fn(), prefetch: vi.fn() }),
}));
vi.mock("next/link", () => ({
  default: ({ children, href }: { children: React.ReactNode; href: string }) => <a href={href}>{children}</a>,
}));
vi.mock("next/image", () => ({
  default: ({ alt }: { alt: string }) => <span role="img" aria-label={alt} />,
}));

const requestPasswordReset = vi.fn();
const verifyPasswordResetCode = vi.fn();
vi.mock("@/lib/api", () => ({
  api: {
    requestPasswordReset: (email: string) => requestPasswordReset(email),
    verifyPasswordResetCode: (email: string, code: string) => verifyPasswordResetCode(email, code),
  },
}));

import { renderWithProviders as render } from "@/test/render";
import ForgotPassword from "./page";

async function reachCodeStep() {
  requestPasswordReset.mockResolvedValue({ data: { message: "sent" }, status: 200 });
  render(<ForgotPassword />);
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "sarah.chen@company.com" } });
  fireEvent.click(screen.getByRole("button", { name: "Send code" }));
  await screen.findByRole("heading", { name: "Check your email" });
}

describe("Forgot password", () => {
  beforeEach(() => {
    push.mockReset();
    requestPasswordReset.mockReset();
    verifyPasswordResetCode.mockReset();
    sessionStorage.clear();
  });

  it("shows the invalid email state without calling the API", () => {
    render(<ForgotPassword />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "sarah@" } });
    fireEvent.click(screen.getByRole("button", { name: "Send code" }));
    expect(screen.getByText("Please enter a valid email address.")).toBeInTheDocument();
    expect(requestPasswordReset).not.toHaveBeenCalled();
  });

  it("sends the code and asks for it, with resend on a countdown", async () => {
    await reachCodeStep();
    expect(requestPasswordReset).toHaveBeenCalledWith("sarah.chen@company.com");
    expect(screen.getByText("sarah.chen@company.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Send a new code in \d+s/ })).toBeDisabled();
  });

  it("keeps digits only in the code field", async () => {
    await reachCodeStep();
    const field = screen.getByLabelText("6-digit code") as HTMLInputElement;
    fireEvent.change(field, { target: { value: "12 3a4-5678" } });
    expect(field.value).toBe("123456");
  });

  it("a correct code saves the reset token and moves on", async () => {
    await reachCodeStep();
    verifyPasswordResetCode.mockResolvedValue({ data: { reset_token: "tok" }, status: 200 });
    fireEvent.change(screen.getByLabelText("6-digit code"), { target: { value: "123456" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/reset-password"));
    expect(verifyPasswordResetCode).toHaveBeenCalledWith("sarah.chen@company.com", "123456");
    expect(sessionStorage.getItem("flobrain_reset_token")).toBe("tok");
  });

  it("a wrong code shows the backend's message", async () => {
    await reachCodeStep();
    verifyPasswordResetCode.mockResolvedValue({ error: "This code is wrong or has expired.", status: 400 });
    fireEvent.change(screen.getByLabelText("6-digit code"), { target: { value: "000000" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByText("This code is wrong or has expired.")).toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
  });
});
