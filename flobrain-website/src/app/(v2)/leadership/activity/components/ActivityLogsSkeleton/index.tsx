import { ACTIVITY_PAGE_SIZE } from "../../activity-logs";

const bar = "fb-v2-activity-skeleton-bar animate-pulse";

/** Placeholder matching the cards, filter row and table while logs load. */
export function ActivityLogsSkeleton() {
  return (
    <div className="fb-v2-activity-body" role="status" aria-label="Loading activity logs">
      <div className="fb-v2-activity-summary">
        {[0, 1, 2].map((card) => (
          <div key={card} className="fb-v2-activity-card">
            <span className={`${bar} h-2.5 w-24`} />
            <span className={`${bar} h-5 w-10`} />
            <span className={`${bar} h-2.5 w-20`} />
          </div>
        ))}
      </div>
      <div className="fb-v2-activity-filters">
        {[0, 1, 2, 3].map((filter) => (
          <span key={filter} className={`${bar} mx-auto h-6 w-full max-w-[11rem]`} />
        ))}
      </div>
      <div className="fb-v2-activity-table-scroll">
        <div className="fb-v2-activity-skeleton-head" />
        {Array.from({ length: ACTIVITY_PAGE_SIZE }, (_, row) => (
          <div key={row} className="fb-v2-activity-skeleton-row">
            {[0, 1, 2, 3, 4].map((cell) => (
              <span key={cell} className={`${bar} h-2.5`} />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
