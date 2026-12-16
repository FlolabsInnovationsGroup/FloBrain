import { fireEvent, screen, within } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import { InternsHome } from "./InternsHome";
import { mockInterns } from "./mockData";

vi.mock("@/lib/v2-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/v2-api")>();
  return {
    ...actual,
    fetchInterns: vi.fn().mockResolvedValue([]),
  };
});

describe("InternsHome", () => {
  it("falls back to mock interns when the API returns no data", async () => {
    renderWithProviders(<InternsHome />);

    expect(await screen.findByRole("heading", { name: mockInterns[0].name })).toBeInTheDocument();

    mockInterns.forEach((intern) => {
      expect(screen.getByRole("heading", { name: intern.name })).toBeInTheDocument();
      expect(screen.getByText(intern.designation)).toBeInTheDocument();
      expect(screen.getByText(intern.specialization)).toBeInTheDocument();
    });
  });

  it("shows the intern count per team instead of team filter tabs", async () => {
    renderWithProviders(<InternsHome />);

    const summary = await screen.findByRole("list", { name: "Interns per team" });

    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();

    mockInterns.forEach((intern) => {
      expect(within(summary).getByText(intern.team)).toBeInTheDocument();
    });

    const teamTwo = within(summary).getByText("Team 2").closest("li");
    expect(teamTwo).toHaveTextContent("2");
  });

  it("filters the intern list when a team box is clicked", async () => {
    renderWithProviders(<InternsHome />);

    const summary = await screen.findByRole("list", { name: "Interns per team" });
    const teamTwo = within(summary).getByRole("button", { name: /Team 2/ });

    fireEvent.click(teamTwo);

    expect(teamTwo).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("2 interns")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Claudia Lopez" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Maya Patel" })).toBeInTheDocument();

    fireEvent.click(teamTwo);

    expect(teamTwo).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByText("9 interns")).toBeInTheDocument();
  });

  it("resets the team filter with the All button", async () => {
    renderWithProviders(<InternsHome />);

    const summary = await screen.findByRole("list", { name: "Interns per team" });
    const allButton = within(summary).getByRole("button", { name: /All/ });
    expect(allButton).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(within(summary).getByRole("button", { name: /Team 2/ }));

    expect(screen.getByText("2 interns")).toBeInTheDocument();
    expect(allButton).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(allButton);

    expect(allButton).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("9 interns")).toBeInTheDocument();
  });
});
