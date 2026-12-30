import { Mountain } from "lucide-react";

import { formatFloCash } from "../format";
import type { MerchItem } from "../types";

/** One merch item. */
export function MerchCard({
  item,
  affordable,
  busy = false,
  onRedeem,
}: {
  item: MerchItem;
  /** False when the price is more than the available balance. */
  affordable: boolean;
  /** True while any redemption is being saved. */
  busy?: boolean;
  onRedeem?: (item: MerchItem) => void;
}) {
  const titleId = `merch-${item.id}`;
  const priceId = `merch-${item.id}-price`;

  return (
    <article className="fb-v2-lb-merch" aria-labelledby={titleId}>
      <div className="fb-v2-lb-merch-image">
        {item.imageUrl ? (
          // Product photos can be on any host, which next/image does not allow.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={item.imageUrl} alt="" />
        ) : (
          <Mountain size={30} fill="currentColor" strokeWidth={1} aria-hidden="true" />
        )}
      </div>
      <h4 id={titleId} className="fb-v2-lb-merch-name">
        {item.name}
      </h4>
      <p className="fb-v2-lb-merch-category">
        {item.category.charAt(0).toUpperCase() + item.category.slice(1)}
      </p>
      <p id={priceId} className="fb-v2-lb-merch-price">
        {formatFloCash(item.price)}
      </p>
      <button
        type="button"
        className="fb-v2-lb-merch-redeem"
        aria-describedby={`${titleId} ${priceId}`}
        disabled={!affordable || busy}
        title={affordable ? undefined : "Not enough FloCash yet"}
        onClick={() => onRedeem?.(item)}
      >
        Redeem
      </button>
    </article>
  );
}
