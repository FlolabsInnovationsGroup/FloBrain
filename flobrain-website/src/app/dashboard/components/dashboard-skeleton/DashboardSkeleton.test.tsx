import { render } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { DashboardSkeleton } from ".";

describe("DashboardSkeleton Component", () => {
  it("should render without crashing", () => {
    const { container } = render(<DashboardSkeleton />);
    expect(container).toBeDefined();
  });

  it("should have animate-pulse class for loading animation", () => {
    const { container } = render(<DashboardSkeleton />);
    const skeletonDiv = container.firstChild as HTMLElement;
    expect(skeletonDiv.className).toContain("animate-pulse");
  });

  it("should render header skeleton elements", () => {
    const { container } = render(<DashboardSkeleton />);
    const headerSkeletons = container.querySelectorAll(".mb-8 > div");
    expect(headerSkeletons.length).toBeGreaterThan(0);
  });

  it("should render the System Health skeleton section", () => {
    const { container } = render(<DashboardSkeleton />);
    expect(
      container.querySelector('[style*="width: 680px"][style*="height: 430px"]')
    ).toBeInTheDocument();
  });

  it("should not render a Memory Activity skeleton while that card is hidden", () => {
    const { container } = render(<DashboardSkeleton />);
    expect(
      container.querySelector('[style*="width: 680px"][style*="height: 508px"]')
    ).not.toBeInTheDocument();
  });

  it("should render the Workflow Engine skeleton with alert placeholders", () => {
    const { container } = render(<DashboardSkeleton />);
    const alertPlaceholders = container.querySelectorAll('[style*="border"]');
    expect(alertPlaceholders.length).toBeGreaterThanOrEqual(2);
  });
});
