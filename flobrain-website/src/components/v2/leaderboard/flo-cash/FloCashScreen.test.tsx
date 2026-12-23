import { fireEvent, render, screen, within } from "@testing-library/react";
import { usePathname } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { FloCashScreen, RECENT_TRANSACTION_COUNT } from "./FloCashScreen";
import { FLO_CASH_DATA } from "./mockData";

function renderScreen(data = FLO_CASH_DATA) {
  return render(<FloCashScreen data={data} />);
}

function historyRows() {
  return within(screen.getByRole("list", { name: "Transactions" })).getAllByRole("listitem");
}

describe("FloCashScreen", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/leaderboard/flo-cash");
  });

  it("marks the Flo-Cash tab and shows the wallet balance", () => {
    renderScreen();

    const tabs = screen.getByRole("navigation", { name: "Leaderboard views" });
    expect(within(tabs).getByRole("link", { name: "Flo-Cash" })).toHaveAttribute(
      "aria-current",
      "page"
    );

    const wallet = screen.getByRole("region", { name: "FloCash Wallet" });
    expect(within(wallet).getByText("1,240")).toBeInTheDocument();
    expect(within(wallet).getByText("available FloCash")).toBeInTheDocument();
    expect(within(wallet).getByText("ƒ1,980")).toBeInTheDocument();
  });

  it("shows recent transactions with signed amounts, then the full history on request", () => {
    renderScreen();

    const rows = historyRows();
    expect(rows).toHaveLength(RECENT_TRANSACTION_COUNT);
    expect(rows[0]).toHaveTextContent("Dec. 11");
    expect(rows[0]).toHaveTextContent("Engagement points, 320 this week");
    expect(rows[0]).toHaveTextContent("Earned +ƒ320");
    expect(rows[3]).toHaveTextContent("Spent -ƒ180");

    const toggle = screen.getByRole("button", { name: "View full history" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(historyRows()).toHaveLength(FLO_CASH_DATA.transactions.length);
    expect(screen.getByRole("button", { name: "Show recent only" })).toHaveAttribute(
      "aria-expanded",
      "true"
    );
  });

  it("filters history by earned and spent", () => {
    renderScreen();
    const filters = screen.getByRole("group", { name: "Filter history" });

    fireEvent.click(within(filters).getByRole("button", { name: "Spent" }));
    const spent = historyRows();
    expect(spent).toHaveLength(2);
    expect(spent.every((row) => row.textContent?.includes("Redeemed"))).toBe(true);
    // Two rows fit on one page, so there is nothing more to show.
    expect(screen.queryByRole("button", { name: "View full history" })).not.toBeInTheDocument();

    fireEvent.click(within(filters).getByRole("button", { name: "Earned" }));
    expect(historyRows().every((row) => row.textContent?.includes("+ƒ"))).toBe(true);
  });

  it("shows an empty message when nothing matches the history filter", () => {
    renderScreen({
      ...FLO_CASH_DATA,
      transactions: FLO_CASH_DATA.transactions.filter((t) => t.amount > 0),
    });

    fireEvent.click(screen.getByRole("button", { name: "Spent" }));
    expect(screen.getByText("You haven't redeemed anything yet.")).toBeInTheDocument();
  });

  it("filters merch by category and price", () => {
    renderScreen();
    const merch = () =>
      within(screen.getByRole("list", { name: "Merch" }))
        .getAllByRole("heading")
        .map((heading) => heading.textContent);
    const filters = screen.getByRole("group", { name: "Filter merch" });

    expect(merch()).toHaveLength(6);

    fireEvent.click(within(filters).getByRole("button", { name: "Desk" }));
    expect(merch()).toEqual(["FloLabs Coffee Mug", "FloBrain Mousepad"]);

    fireEvent.click(within(filters).getByRole("button", { name: "Apparel" }));
    expect(merch()).toEqual([
      "FloLabs Hoodie",
      "UX Team Crewneck",
      "MoodChanger Tank",
      "Robotics Tee",
    ]);

    const under = within(filters).getByRole("button", { name: "Under ƒ500" });
    fireEvent.click(under);
    expect(under).toHaveAttribute("aria-pressed", "true");
    expect(merch()).toEqual([
      "MoodChanger Tank",
      "Robotics Tee",
      "FloLabs Coffee Mug",
      "FloBrain Mousepad",
    ]);
  });

  it("shows each item's category and price, and disables Redeem when it costs too much", () => {
    renderScreen({ ...FLO_CASH_DATA, balance: 500 });

    const hoodie = screen.getByRole("article", { name: "FloLabs Hoodie" });
    expect(within(hoodie).getByText("Apparel")).toBeInTheDocument();
    expect(within(hoodie).getByText("ƒ800")).toBeInTheDocument();
    expect(within(hoodie).getByRole("button", { name: "Redeem" })).toBeDisabled();

    const tank = screen.getByRole("article", { name: "MoodChanger Tank" });
    expect(within(tank).getByRole("button", { name: "Redeem" })).toBeEnabled();
  });
});
