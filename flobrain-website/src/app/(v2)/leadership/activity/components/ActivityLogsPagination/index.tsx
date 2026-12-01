import { ArrowLeft, ArrowRight } from "lucide-react";
import { getPageRange, getPaginationItems } from "../../activity-logs";

type ActivityLogsPaginationProps = {
  page: number;
  pageCount: number;
  pageSize: number;
  totalItems: number;
  onPageChange: (page: number) => void;
};

export function ActivityLogsPagination({
  page,
  pageCount,
  pageSize,
  totalItems,
  onPageChange,
}: ActivityLogsPaginationProps) {
  const { from, to } = getPageRange(page, pageSize, totalItems);
  const items = getPaginationItems(page, pageCount);

  return (
    <div className="fb-v2-activity-pagination">
      <p aria-live="polite">
        Showing {from} to {to} of {totalItems} {totalItems === 1 ? "activity" : "activities"}
      </p>
      <nav aria-label="Activity log pages">
        <ul className="fb-v2-activity-pages">
          <li>
            <button
              type="button"
              className="fb-v2-activity-page-btn"
              onClick={() => onPageChange(page - 1)}
              disabled={page <= 1}
              aria-label="Previous page"
            >
              <ArrowLeft size={12} aria-hidden="true" /> Prev
            </button>
          </li>
          {items.map((item, index) =>
            item === "ellipsis" ? (
              <li key={`ellipsis-${index}`} className="fb-v2-activity-page-gap" aria-hidden="true">
                …
              </li>
            ) : (
              <li key={item}>
                <button
                  type="button"
                  className="fb-v2-activity-page-btn"
                  onClick={() => onPageChange(item)}
                  aria-label={`Page ${item}`}
                  aria-current={item === page ? "page" : undefined}
                >
                  {item}
                </button>
              </li>
            ),
          )}
          <li>
            <button
              type="button"
              className="fb-v2-activity-page-btn"
              onClick={() => onPageChange(page + 1)}
              disabled={page >= pageCount}
              aria-label="Next page"
            >
              Next <ArrowRight size={12} aria-hidden="true" />
            </button>
          </li>
        </ul>
      </nav>
    </div>
  );
}
