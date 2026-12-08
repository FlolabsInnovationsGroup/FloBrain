import { screen } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import { InternsHome } from ".";
import { mockInterns } from "../mockData";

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

    expect(
      await screen.findByRole("heading", { name: mockInterns[0].name })
    ).toBeInTheDocument();

    mockInterns.forEach((intern) => {
      expect(screen.getByRole("heading", { name: intern.name })).toBeInTheDocument();
      expect(screen.getByText(intern.designation)).toBeInTheDocument();
      expect(screen.getByText(intern.specialization)).toBeInTheDocument();
    });
  });
});
