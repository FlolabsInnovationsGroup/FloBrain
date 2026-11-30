import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import Pricing from "./page";
import { PLANS } from "./plans";

vi.mock("lucide-react", () => ({
  Check: () => <div data-testid="check-icon" />,
  Brain: () => <div data-testid="brain-icon" />,
  Zap: () => <div data-testid="zap-icon" />,
  Building2: () => <div data-testid="building2-icon" />,
  Crown: () => <div data-testid="crown-icon" />,
}));

describe("Pricing Component", () => {
  it("renders a card for every plan", () => {
    render(<Pricing />);
    for (const plan of PLANS) {
      expect(screen.getByRole("heading", { level: 3, name: plan.name })).toBeInTheDocument();
    }
  });

  // The plan buttons were commented out in PricingCard until checkout is connected
  // to the backend (b3373912). Restore the popup tests when they come back.
  it("hides the plan buttons until checkout is connected", () => {
    render(<Pricing />);
    for (const plan of PLANS) {
      expect(screen.queryByRole("button", { name: plan.buttonText })).not.toBeInTheDocument();
    }
  });
});
