import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { usePathname } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { fetchFloCash, redeemMerch } from "@/lib/api/rewards";
import { renderWithProviders } from "@/test/render";

import { FloCashRoute } from "./FloCashRoute";
import { FLO_CASH_DATA } from "./mockData";

vi.mock("@/lib/api/rewards", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/rewards")>()),
  fetchFloCash: vi.fn(),
  redeemMerch: vi.fn(),
}));

async function clickRedeem() {
  const mug = await screen.findByRole("article", { name: "FloLabs Coffee Mug" });
  fireEvent.click(within(mug).getByRole("button", { name: "Redeem" }));
}

describe("FloCashRoute", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/leaderboard/flo-cash");
    vi.mocked(fetchFloCash).mockReset().mockResolvedValue(FLO_CASH_DATA);
    vi.mocked(redeemMerch).mockReset();
    vi.spyOn(window, "confirm").mockReturnValue(true);
  });

  it("redeems after confirmation and reloads the wallet", async () => {
    vi.mocked(redeemMerch).mockResolvedValue({ balance: 980 });
    renderWithProviders(<FloCashRoute />);
    await clickRedeem();

    expect(await screen.findByText("FloLabs Coffee Mug redeemed.")).toBeInTheDocument();
    expect(window.confirm).toHaveBeenCalledWith("Redeem FloLabs Coffee Mug for ƒ260?");
    expect(redeemMerch).toHaveBeenCalledWith("m-mug");
    await waitFor(() => expect(fetchFloCash).toHaveBeenCalledTimes(2));
  });

  it("redeems once on a double click", async () => {
    vi.mocked(redeemMerch).mockResolvedValue({ balance: 980 });
    renderWithProviders(<FloCashRoute />);
    const mug = await screen.findByRole("article", { name: "FloLabs Coffee Mug" });
    const button = within(mug).getByRole("button", { name: "Redeem" });
    fireEvent.click(button);
    fireEvent.click(button);
    await screen.findByText("FloLabs Coffee Mug redeemed.");
    expect(redeemMerch).toHaveBeenCalledTimes(1);
  });

  it("spends nothing when the confirmation is dismissed", async () => {
    vi.mocked(window.confirm).mockReturnValue(false);
    renderWithProviders(<FloCashRoute />);
    await clickRedeem();
    expect(redeemMerch).not.toHaveBeenCalled();
  });

  it("shows why a redemption failed", async () => {
    vi.mocked(redeemMerch).mockRejectedValue(new Error("This item is out of stock."));
    renderWithProviders(<FloCashRoute />);
    await clickRedeem();
    expect(await screen.findByRole("alert")).toHaveTextContent("This item is out of stock.");
  });

  it("offers a retry when the wallet can't be loaded", async () => {
    vi.mocked(fetchFloCash).mockRejectedValueOnce(new Error("Network down"));
    renderWithProviders(<FloCashRoute />);
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByText("available FloCash")).toBeInTheDocument();
  });
});
