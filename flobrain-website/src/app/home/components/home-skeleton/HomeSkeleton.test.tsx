import { render } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { HomeSkeleton } from ".";

describe("HomeSkeleton Component", () => {
  it("should render without crashing", () => {
    const { container } = render(<HomeSkeleton />);
    expect(container).toBeDefined();
  });

  it("should have animate-pulse class for loading animation", () => {
    const { container } = render(<HomeSkeleton />);
    const pulsingElement = container.querySelector(".animate-pulse");
    expect(pulsingElement).toBeDefined();
  });

  it("should render hero section skeleton", () => {
    const { container } = render(<HomeSkeleton />);
    const skeletonElements = container.querySelectorAll(".bg-white\\/10");
    expect(skeletonElements.length).toBeGreaterThan(0);
  });

  it("should render 3 workflow step skeletons in the left sidebar", () => {
    const { container } = render(<HomeSkeleton />);
    const workflowSteps = container.querySelectorAll("aside:first-of-type .space-y-8 > div");
    expect(workflowSteps.length).toBe(3);
  });

  it("should render the core status display between both sidebars", () => {
    const { container } = render(<HomeSkeleton />);
    expect(container.querySelectorAll("aside")).toHaveLength(2);
    expect(container.querySelector('main [style*="width: 400px"]')).toBeInTheDocument();
  });
});
