import { Mountain } from "lucide-react";

import { formatFloCash } from "../format";
import type { MerchCategory, MerchItem } from "../types";

export const MERCH_CATEGORY_LABEL: Record<MerchCategory, string> = {
  apparel: "Apparel",
  desk: "Desk",
};

/** One merch item. Redeem is UI-only until the redemption API exists. */
export function MerchCard({
  item,
  affordable,
  onRedeem,
}: {
  item: MerchItem;
  /** False when the price is more than the available balance. */
  affordable: boolean;
  onRedeem?: (item: MerchItem) => void;
}) {
  const titleId = `merch-${item.id}`;
  const priceId = `merch-${item.id}-price`;

  return (
    <article className="fb-v2-lb-merch" aria-labelledby={titleId}>
      <div className="fb-v2-lb-merch-image">
        {item.imageUrl ? (
          // Product photos come from the API later; plain <img> keeps this UI-only.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={item.imageUrl} alt="" />
        ) : (
          <Mountain size={30} fill="currentColor" strokeWidth={1} aria-hidden="true" />
        )}
      </div>
      <h4 id={titleId} className="fb-v2-lb-merch-name">
        {item.name}
      </h4>
      <p className="fb-v2-lb-merch-category">{MERCH_CATEGORY_LABEL[item.category]}</p>
      <p id={priceId} className="fb-v2-lb-merch-price">
        {formatFloCash(item.price)}
      </p>
      <button
        type="button"
        className="fb-v2-lb-merch-redeem"
        aria-describedby={`${titleId} ${priceId}`}
        disabled={!affordable}
        title={affordable ? undefined : "Not enough FloCash yet"}
        onClick={() => onRedeem?.(item)}
      >
        Redeem
      </button>
    </article>
  );
}
