import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import LeadershipActivityLogPanel from "./LeadershipActivityLogPanel";
import { ACTIVITY_LOGS } from "./activityMockData";

function dataRows() {
  const [, body] = screen.getAllByRole("rowgroup");
  return within(body)
    .getAllByRole("row")
    .filter((row) => row.getAttribute("aria-hidden") !== "true");
}

describe("LeadershipActivityLogPanel", () => {
  it("renders metrics, the column headers and the first page of 7", () => {
    render(<LeadershipActivityLogPanel />);

    expect(screen.getByRole("heading", { name: "Total Activities" })).toBeInTheDocument();
    expect(screen.getByText(String(ACTIVITY_LOGS.length))).toBeInTheDocument();
    for (const name of ["Date", "User", "Role", "Project", "Activity Details", "Time Logged", "Total"]) {
      expect(screen.getByRole("columnheader", { name })).toBeInTheDocument();
    }
    expect(dataRows()).toHaveLength(7);
    expect(screen.getByText(`Showing 1 to 7 of ${ACTIVITY_LOGS.length} activities`)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Prev/ })).toBeDisabled();
  });

  it("pages through results", () => {
    render(<LeadershipActivityLogPanel />);

    fireEvent.click(screen.getByRole("button", { name: /Next/ }));
    expect(screen.getByText(`Showing 8 to 14 of ${ACTIVITY_LOGS.length} activities`)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Page 2" })).toHaveAttribute("aria-current", "page");
  });

  it("filters by user and resets to the first page", () => {
    render(<LeadershipActivityLogPanel />);

    fireEvent.click(screen.getByRole("button", { name: "Page 2" }));
    fireEvent.change(screen.getByRole("combobox", { name: "Filter by intern" }), {
      target: { value: "Chilo" },
    });

    const expected = ACTIVITY_LOGS.filter((log) => log.user === "Chilo").length;
    expect(
      screen.getByText(`Showing 1 to ${Math.min(7, expected)} of ${expected} activities`),
    ).toBeInTheDocument();
    for (const row of dataRows()) expect(row).toHaveTextContent("Chilo");
  });

  it("shows an empty message when nothing matches", () => {
    render(<LeadershipActivityLogPanel logs={[]} />);

    expect(screen.getByText("No activities match these filters.")).toBeInTheDocument();
    expect(screen.getByText("Showing 0 activities")).toBeInTheDocument();
  });
});
