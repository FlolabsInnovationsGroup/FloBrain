import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render as rtlRender, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import { describe, it, expect } from "vitest";
import Contact from "./page";

function render(ui: ReactElement) {
  return rtlRender(<QueryClientProvider client={new QueryClient()}>{ui}</QueryClientProvider>);
}

describe("Contact Page", () => {
  it("should render the page without crashing", () => {
    const { container } = render(<Contact />);
    expect(container).toBeDefined();
  });

  it("should render the hero heading", () => {
    render(<Contact />);
    expect(screen.getByText("Scale Your AI Intelligence")).toBeDefined();
  });

  it("should render the contact form", () => {
    render(<Contact />);
    expect(screen.getByText("Get in Touch")).toBeDefined();
  });

  it("should render the direct contact section", () => {
    render(<Contact />);
    expect(screen.getByText("Direct Contact")).toBeDefined();
  });

  it("should render support email link", () => {
    render(<Contact />);
    expect(screen.getByText("support@flobrain.ai")).toBeDefined();
  });
});
