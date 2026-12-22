import { fireEvent, render, screen, within } from "@testing-library/react";
import { usePathname } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { RecognitionScreen } from "./RecognitionScreen";
import { RECOGNITION_DATA } from "./mockData";

function renderScreen(data = RECOGNITION_DATA) {
  return render(<RecognitionScreen data={data} />);
}

function wallNames() {
  return within(screen.getByRole("list", { name: "Recognitions" }))
    .getAllByRole("heading", { level: 4 })
    .map((heading) => heading.textContent);
}

describe("RecognitionScreen", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/leaderboard/recognition");
  });

  it("marks the Recognition tab as current", () => {
    renderScreen();

    const tabs = screen.getByRole("navigation", { name: "Leaderboard views" });
    expect(within(tabs).getByRole("link", { name: "Recognition" })).toHaveAttribute(
      "aria-current",
      "page"
    );
  });

  it("shows every recognition card with its details", () => {
    renderScreen();

    expect(wallNames()).toEqual([
      "Ceren Genc",
      "Dina Tarek",
      "Mohamed A.",
      "Claudia Lopez (you)",
      "Paula Reyes",
      "Salih Faris",
    ]);

    const ceren = screen.getByRole("article", { name: "Ceren Genc" });
    expect(within(ceren).getByText("CG")).toBeInTheDocument();
    expect(within(ceren).getByText("Carried the Robotics sprint")).toBeInTheDocument();
    expect(
      within(ceren).getByText("Unblocked the whole team on sensor fusion, twice in one week.")
    ).toBeInTheDocument();
    expect(within(ceren).getByText("2d ago")).toHaveAttribute("datetime", "2026-12-13");
    expect(within(ceren).getByText("Nominated by Salih")).toBeInTheDocument();
    expect(within(ceren).getByText("Team impact")).toBeInTheDocument();

    expect(
      within(screen.getByRole("article", { name: "Salih Faris" })).getByText("1w ago")
    ).toBeInTheDocument();
  });

  it("highlights only recognitions about the current user", () => {
    renderScreen();

    const highlighted = screen
      .getAllByRole("article")
      .filter((card) => card.hasAttribute("data-highlighted"));
    expect(highlighted).toHaveLength(1);
    expect(within(highlighted[0]).getByRole("heading")).toHaveTextContent("Claudia Lopez (you)");
  });

  it("filters the wall by everyone, my team and about me", () => {
    renderScreen();
    const filters = screen.getByRole("group", { name: "Filter recognitions" });

    fireEvent.click(within(filters).getByRole("button", { name: "My team" }));
    expect(within(filters).getByRole("button", { name: "My team" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(wallNames()).toEqual(["Dina Tarek", "Claudia Lopez (you)", "Paula Reyes"]);

    fireEvent.click(within(filters).getByRole("button", { name: "About me" }));
    expect(wallNames()).toEqual(["Claudia Lopez (you)"]);

    fireEvent.click(within(filters).getByRole("button", { name: "Everyone" }));
    expect(wallNames()).toHaveLength(6);
  });

  it("shows an empty message when no recognition matches", () => {
    renderScreen({
      ...RECOGNITION_DATA,
      recognitions: RECOGNITION_DATA.recognitions.filter((r) => !r.recipient.isYou),
    });

    fireEvent.click(screen.getByRole("button", { name: "About me" }));
    expect(screen.getByText("No recognitions about you yet this term.")).toBeInTheDocument();
  });

  it("summarises your recognition and offers the Nominate action", () => {
    renderScreen();

    const panel = screen.getByRole("region", { name: "About You" });
    expect(within(panel).getByText("4")).toBeInTheDocument();
    expect(within(panel).getByText("recognitions received this term")).toBeInTheDocument();
    expect(within(panel).getByText("2 nominations sent")).toBeInTheDocument();
    expect(within(panel).getByText("+ƒ100 earned")).toBeInTheDocument();
    expect(within(panel).getByRole("button", { name: "Nominate a Teammate" })).toBeEnabled();
  });

  it("ranks the most recognised teammates with bars relative to the top count", () => {
    renderScreen();

    const panel = screen.getByRole("region", { name: "Most Recognised" });
    const rows = within(panel).getAllByRole("listitem");
    expect(rows.map((row) => row.textContent)).toEqual([
      "1CGCeren Genc6",
      "2DTDina Tarek5",
      "3MAMohamed A.4",
      "4CLClaudia Lopez4",
      "5SFSalih Faris3",
    ]);

    expect(
      within(panel).getByRole("progressbar", { name: "Ceren Genc recognitions" })
    ).toHaveAttribute("aria-valuenow", "100");
    expect(
      within(panel).getByRole("progressbar", { name: "Salih Faris recognitions" })
    ).toHaveAttribute("aria-valuenow", "50");
    expect(within(panel).getByText("Recognition is never turned into rank.")).toBeInTheDocument();
  });
});
