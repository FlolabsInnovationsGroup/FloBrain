import { fireEvent, render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import HelpSettings from ".";

describe("HelpSettings", () => {
  it("renders every FAQ question collapsed", () => {
    render(<HelpSettings />);
    const questions = screen.getAllByRole("button");
    expect(questions).toHaveLength(4);
    for (const question of questions) {
      expect(question).toHaveAttribute("aria-expanded", "false");
    }
  });

  it("expands one answer at a time", () => {
    render(<HelpSettings />);
    const [first, second] = screen.getAllByRole("button");

    fireEvent.click(first);
    expect(first).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(/interconnected knowledge graph/)).toBeInTheDocument();

    fireEvent.click(second);
    expect(first).toHaveAttribute("aria-expanded", "false");
    expect(second).toHaveAttribute("aria-expanded", "true");
    expect(screen.queryByText(/interconnected knowledge graph/)).not.toBeInTheDocument();
  });

  it("collapses an open answer when its question is clicked again", () => {
    render(<HelpSettings />);
    const [first] = screen.getAllByRole("button");

    fireEvent.click(first);
    fireEvent.click(first);
    expect(first).toHaveAttribute("aria-expanded", "false");
  });
});
