import { beforeEach, describe, expect, it, vi } from "vitest";

const { get, post } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("../axios", () => ({ apiClient: { get, post } }));

import { fetchFloCash, fetchRecognitions, redeemMerch, submitNomination, toneFor } from "./rewards";

beforeEach(() => {
  get.mockReset();
  post.mockReset();
});

describe("Flo Cash requests", () => {
  it("loads every ledger page and adapts dates and categories", async () => {
    const page = (id: string) => ({
      data: {
        balance: 40,
        earnedThisTerm: 90,
        transactions: [{ id, date: "2026-12-11T12:00:00Z", description: "x", amount: 10 }],
        merch: [{ id: "m", name: "Mug", category: " Desk", price: 5, imageUrl: "" }],
        pagination: { total_pages: 2 },
      },
    });
    get.mockResolvedValueOnce(page("a")).mockResolvedValueOnce(page("b"));

    const data = await fetchFloCash();

    expect(get).toHaveBeenLastCalledWith("/api/flo-cash/", { params: { page: 2, page_size: 100 } });
    expect(data.transactions.map((row) => row.id)).toEqual(["a", "b"]);
    expect(data.transactions[0].date).toBe("2026-12-11");
    expect(data.merch[0].category).toBe("desk");
  });

  it("redeems by item id", async () => {
    post.mockResolvedValue({ data: { balance: 1 } });
    await redeemMerch("m-1");
    expect(post).toHaveBeenCalledWith("/api/flo-cash/redeem/", { item_id: "m-1" });
  });
});

describe("recognition requests", () => {
  it("gives each person one avatar colour on the wall and in the ranking", async () => {
    const ada = { id: "u-ada", name: "Ada", initials: "AD" };
    get.mockResolvedValue({
      data: {
        asOf: "2026-12-30",
        recognitions: [{ id: "r1", recipient: { ...ada, isYou: false } }],
        you: {},
        mostRecognised: [{ ...ada, count: 2 }],
        nominationReward: 0,
      },
    });

    const data = await fetchRecognitions();

    expect(data.recognitions[0].recipient.tone).toBe(toneFor("u-ada"));
    expect(data.mostRecognised[0].tone).toBe(toneFor("u-ada"));
  });

  it("posts a nomination", async () => {
    post.mockResolvedValue({ data: { status: "pending", nominationsLeftThisWeek: 4 } });
    const payload = { nominee_id: "u", category: "guidance", title: "t", message: "m" } as const;
    await submitNomination(payload);
    expect(post).toHaveBeenCalledWith("/api/recognitions/", payload);
  });
});
