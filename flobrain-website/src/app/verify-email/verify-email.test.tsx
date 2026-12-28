import { screen, waitFor } from "@testing-library/react";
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
vi.mock("@/lib/api", () => ({ api: { verifyEmail: (t: string) => verifyEmail(t) } }));

import { renderWithProviders as render } from "@/test/render";
import VerifyEmailPage from "./page";

describe("verify email page", () => {
  beforeEach(() => {
    verifyEmail.mockReset();
    push.mockReset();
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

  it("does not call the backend without a token", async () => {
    params = new URLSearchParams();
    render(<VerifyEmailPage />);
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("incomplete"));
    expect(verifyEmail).not.toHaveBeenCalled();
  });
});
