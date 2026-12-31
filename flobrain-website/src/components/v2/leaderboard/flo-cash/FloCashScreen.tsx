"use client";

import { useMemo, useState } from "react";

import { formatFloCash } from "../format";
import { LeaderboardView } from "../LeaderboardView";
import { FilterPills, SectionHead, type FilterOption } from "../primitives";
import type { FloCashData, FloCashTransactionKind, MerchItem } from "../types";
import { MerchCard } from "./MerchCard";
import { TransactionList } from "./TransactionList";
import { WalletSummary } from "./WalletSummary";

/** Rows shown before "View full history". */
export const RECENT_TRANSACTION_COUNT = 8;
/** Price cap for the "Under ƒ500" merch filter. */
const BUDGET_LIMIT = 500;

type HistoryFilter = "all" | FloCashTransactionKind;
type MerchFilter = "all" | "apparel" | "desk" | "budget";

const HISTORY_OPTIONS: readonly FilterOption<HistoryFilter>[] = [
  { value: "all", label: "All" },
  { value: "earned", label: "Earned" },
  { value: "spent", label: "Spent" },
];

const MERCH_OPTIONS: readonly FilterOption<MerchFilter>[] = [
  { value: "all", label: "All" },
  { value: "apparel", label: "Apparel" },
  { value: "desk", label: "Desk" },
  { value: "budget", label: `Under ${formatFloCash(BUDGET_LIMIT)}` },
];

const HISTORY_EMPTY: Record<HistoryFilter, string> = {
  all: "No FloCash activity yet.",
  earned: "No FloCash earned yet.",
  spent: "You haven't redeemed anything yet.",
};

function matchesMerch(item: MerchItem, filter: MerchFilter): boolean {
  if (filter === "budget") return item.price < BUDGET_LIMIT;
  return filter === "all" || item.category === filter;
}

/** /leaderboard/flo-cash */
export function FloCashScreen({
  data,
  onRedeem,
  redeeming = false,
  redeemed,
  redeemError,
}: {
  data: FloCashData;
  onRedeem?: (item: MerchItem) => void;
  redeeming?: boolean;
  /** Name of the item that was just redeemed. */
  redeemed?: string;
  redeemError?: string;
}) {
  const [historyFilter, setHistoryFilter] = useState<HistoryFilter>("all");
  const [showAll, setShowAll] = useState(false);
  const [merchFilter, setMerchFilter] = useState<MerchFilter>("all");

  const history = useMemo(
    () =>
      data.transactions.filter((transaction) => {
        if (historyFilter === "earned") return transaction.amount > 0;
        if (historyFilter === "spent") return transaction.amount < 0;
        return true;
      }),
    [data.transactions, historyFilter]
  );
  const visibleHistory = showAll ? history : history.slice(0, RECENT_TRANSACTION_COUNT);
  const hasMore = history.length > RECENT_TRANSACTION_COUNT;

  const merch = data.merch.filter((item) => matchesMerch(item, merchFilter));

  return (
    <LeaderboardView title="Flo-Cash" columns="wallet">
      <section className="lb-panel fb-v2-lb-main-panel" aria-labelledby="flocash-wallet">
        <SectionHead
          id="flocash-wallet"
          title="FloCash Wallet"
          meta="earned from points, badges and challenges"
        />
        <WalletSummary balance={data.balance} earnedThisTerm={data.earnedThisTerm} />

        <div className="fb-v2-lb-history-head">
          <h4 id="flocash-history" className="fb-v2-lb-eyebrow">
            History
          </h4>
          <FilterPills
            label="Filter history"
            options={HISTORY_OPTIONS}
            value={historyFilter}
            onChange={setHistoryFilter}
          />
        </div>

        <TransactionList
          id="flocash-history-list"
          transactions={visibleHistory}
          emptyMessage={HISTORY_EMPTY[historyFilter]}
        />

        {hasMore ? (
          <button
            type="button"
            className="fb-v2-lb-link"
            aria-expanded={showAll}
            aria-controls="flocash-history-list"
            onClick={() => setShowAll((value) => !value)}
          >
            {showAll ? "Show recent only" : "View full history"}
          </button>
        ) : null}
      </section>

      <section className="lb-panel fb-v2-lb-main-panel" aria-labelledby="flocash-merch">
        <SectionHead id="flocash-merch" title="Redeem Merch" meta="ships to your FloLabs office" />
        <FilterPills
          label="Filter merch"
          options={MERCH_OPTIONS}
          value={merchFilter}
          onChange={setMerchFilter}
        />
        {redeemError ? (
          <p role="alert" className="fb-v2-lb-error">
            {redeemError}
          </p>
        ) : null}
        {redeemed ? (
          <p role="status" className="fb-v2-lb-positive">
            {redeemed} redeemed.
          </p>
        ) : null}
        {merch.length === 0 ? (
          <p className="fb-v2-lb-empty">No merch in this category right now.</p>
        ) : (
          <ul className="fb-v2-lb-merch-grid" aria-label="Merch">
            {merch.map((item) => (
              <li key={item.id}>
                <MerchCard
                  item={item}
                  affordable={item.price <= data.balance}
                  busy={redeeming}
                  onRedeem={onRedeem}
                />
              </li>
            ))}
          </ul>
        )}
      </section>
    </LeaderboardView>
  );
}
