import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ContactForm } from "./contact-form";

const submitContact = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  submitContact,
}));

function renderForm() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ContactForm />
    </QueryClientProvider>
  );
}

function fill() {
  fireEvent.change(screen.getByLabelText("Full Name"), { target: { value: "Ada" } });
  fireEvent.change(screen.getByLabelText("Work Email"), { target: { value: "ada@example.com" } });
  fireEvent.change(screen.getByLabelText("Company Type"), { target: { value: "startup" } });
  fireEvent.change(screen.getByLabelText("Message"), { target: { value: "Hello" } });
}

// Braces matter: a function returned from beforeEach runs as a teardown.
beforeEach(() => {
  submitContact.mockReset();
});

describe("ContactForm", { timeout: 30000 }, () => {
  it("validates before sending", () => {
    renderForm();
    fireEvent.change(screen.getByLabelText("Work Email"), { target: { value: "nope" } });
    fireEvent.click(screen.getByRole("button", { name: /send message/i }));
    expect(screen.getByText("Enter a valid email address.")).toBeInTheDocument();
    expect(screen.getByText("Pick a company type.")).toBeInTheDocument();
    expect(submitContact).not.toHaveBeenCalled();
  });

  it("posts the message and confirms", async () => {
    submitContact.mockResolvedValue({ success: true });
    renderForm();
    fill();
    fireEvent.click(screen.getByRole("button", { name: /send message/i }));
    expect(await screen.findByText("Thanks! Your message was sent.")).toBeInTheDocument();
    expect(submitContact).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText("Full Name")).toHaveValue("");
  });

  it("shows field errors returned by the server (422)", async () => {
    const unprocessable = new AxiosError("Unprocessable", "ERR_BAD_REQUEST", undefined, undefined, {
      status: 422,
      statusText: "Unprocessable",
      data: { company_type: ["Must be one of: agency, other."] },
      headers: {},
      config: { headers: new AxiosHeaders() },
    });
    submitContact.mockRejectedValue(unprocessable);
    renderForm();
    fill();
    fireEvent.click(screen.getByRole("button", { name: /send message/i }));
    expect(await screen.findByText("Must be one of: agency, other.")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("button", { name: /send message/i })).toBeEnabled());
  });
});
