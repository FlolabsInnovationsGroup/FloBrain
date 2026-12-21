import { formatFloCash, formatNumber } from "../format";

/** Balance card at the top of the FloCash Wallet panel. */
export function WalletSummary({ balance, earnedThisTerm }: { balance: number; earnedThisTerm: number }) {
  return (
    <div className="fb-v2-lb-wallet">
      <span className="fb-v2-lb-wallet-coin" aria-hidden="true">
        ƒ
      </span>
      <p className="fb-v2-lb-wallet-balance">
        <span className="fb-v2-lb-wallet-amount">{formatNumber(balance)}</span>
        <span className="fb-v2-lb-wallet-caption">available FloCash</span>
      </p>
      <p className="fb-v2-lb-wallet-earned">
        <span className="fb-v2-lb-wallet-caption">Earned this term</span>
        <span className="fb-v2-lb-wallet-earned-amount">{formatFloCash(earnedThisTerm)}</span>
      </p>
    </div>
  );
}
