import { formatFloCash, formatShortDate } from "../format";
import type { FloCashTransaction } from "../types";

/** Wallet history rows: date, what happened, and a signed amount. */
export function TransactionList({
  id,
  transactions,
  emptyMessage,
}: {
  id: string;
  transactions: readonly FloCashTransaction[];
  emptyMessage: string;
}) {
  if (transactions.length === 0) {
    return (
      <p id={id} className="fb-v2-lb-empty">
        {emptyMessage}
      </p>
    );
  }

  return (
    <ul id={id} className="fb-v2-lb-transactions" aria-label="Transactions">
      {transactions.map((transaction) => {
        const spent = transaction.amount < 0;
        return (
          <li key={transaction.id} className="fb-v2-lb-transaction">
            <time className="fb-v2-lb-transaction-date" dateTime={transaction.date}>
              {formatShortDate(transaction.date)}
            </time>
            <span className="fb-v2-lb-transaction-desc">{transaction.description}</span>
            <span
              className={
                spent
                  ? "fb-v2-lb-transaction-amount fb-v2-lb-negative"
                  : "fb-v2-lb-transaction-amount fb-v2-lb-positive"
              }
            >
              <span className="lb-visually-hidden">{spent ? "Spent " : "Earned "}</span>
              {formatFloCash(transaction.amount, { signed: true })}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
