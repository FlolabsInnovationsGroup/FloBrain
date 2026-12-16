import { screen } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { TeamsOverview } from "./TeamsOverview";
import { mockTeams } from "./mockData";
import { renderWithProviders } from "@/test/render";

vi.mock("@/lib/v2-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/v2-api")>();
  return {
    ...actual,
    fetchTeams: vi.fn().mockResolvedValue([]),
  };
});

describe("TeamsOverview", () => {
  it("falls back to the mock teams when the API returns nothing", async () => {
    renderWithProviders(<TeamsOverview />);

    for (const team of mockTeams) {
      expect(await screen.findByRole("heading", { name: team.name })).toBeInTheDocument();
      expect(screen.getByText(`Lead: ${team.lead}`)).toBeInTheDocument();
      expect(screen.getByRole("link", { name: new RegExp(team.name) })).toHaveAttribute(
        "href",
        `/leadership/teams/${team.id}`
      );
    }
  });
});
