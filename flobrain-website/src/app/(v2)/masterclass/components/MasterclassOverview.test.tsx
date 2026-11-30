import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MasterclassOverview } from "./MasterclassOverview";
import { masterclasses } from "./mockMasterclasses";

const sortedByTitleAsc = [...masterclasses].sort((a, b) => a.title.localeCompare(b.title));
const sortedByTitleDesc = [...masterclasses].sort((a, b) => b.title.localeCompare(a.title));

describe("MasterclassOverview", () => {
  it("renders the intro, count and two-column table", () => {
    render(<MasterclassOverview />);

    expect(screen.getByRole("heading", { name: "Masterclasses" })).toBeInTheDocument();
    expect(
      screen.getByText("Masterclasses assigned to you. Each one opens in Notion")
    ).toBeInTheDocument();
    expect(screen.getByText(`${masterclasses.length} Masterclasses`)).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Title" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Notion Page" })).toBeInTheDocument();

    const rows = screen.getAllByRole("row").slice(1);
    expect(rows).toHaveLength(masterclasses.length);

    sortedByTitleAsc.forEach((masterclass, index) => {
      expect(
        within(rows[index]).getByRole("cell", { name: masterclass.title })
      ).toBeInTheDocument();
    });
  });

  it("opens each title's Notion page and sorts A–Z by default", () => {
    render(<MasterclassOverview />);

    const links = screen.getAllByRole("link", { name: "Open in Notion" });
    expect(links).toHaveLength(masterclasses.length);

    links.forEach((link, index) => {
      expect(link).toHaveAttribute("href", sortedByTitleAsc[index].notionUrl);
      expect(link).toHaveAttribute("target", "_blank");
      expect(link.querySelector("svg")).not.toBeNull();
    });

    expect(screen.getByRole("combobox", { name: "Sort masterclasses" })).toHaveValue("asc");
  });

  it("reverses the sort order when Z–A is selected", () => {
    render(<MasterclassOverview />);

    fireEvent.change(screen.getByRole("combobox", { name: "Sort masterclasses" }), {
      target: { value: "desc" },
    });

    const firstRow = screen.getAllByRole("row")[1];
    expect(
      within(firstRow).getByRole("cell", { name: sortedByTitleDesc[0].title })
    ).toBeInTheDocument();
  });
});
