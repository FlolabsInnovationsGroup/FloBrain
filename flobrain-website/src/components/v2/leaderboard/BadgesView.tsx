"use client";

import { Check, Lock } from "lucide-react";
import { useMemo, useState } from "react";

import { cn } from "@/lib/utils";

import { ProgressBar, formatNumber, getBadgeRingClass } from "./primitives";
import type { BadgeItem, LeaderboardOverviewData } from "./mockData";

type BadgeFilter = "all" | "earned" | "locked";

export function BadgesView({ data }: { data: LeaderboardOverviewData["badges"] }) {
  const [filter, setFilter] = useState<BadgeFilter>("all");
  const lockedCount = data.totalCount - data.earnedCount;
  const earnedPercent =
    data.totalCount > 0 ? Math.round((data.earnedCount / data.totalCount) * 100) : 0;

  const filteredItems = useMemo(() => {
    if (filter === "earned") return data.items.filter((item) => item.earned);
    if (filter === "locked") return data.items.filter((item) => !item.earned);
    return data.items;
  }, [data.items, filter]);

  const filters: { id: BadgeFilter; label: string }[] = [
    { id: "all", label: `All ${data.totalCount}` },
    { id: "earned", label: `Earned ${data.earnedCount}` },
    { id: "locked", label: `Locked ${lockedCount}` },
  ];

  return (
    <section className="lb-surface lb-badges-view" id="lb-panel-badges" aria-labelledby="lb-badges-view-title">
      <header className="lb-badges-view-head">
        <div className="lb-badges-title-row">
          <h3 id="lb-badges-view-title" className="lb-view-title">
            Badges
          </h3>
          <span className="lb-badges-meta">{data.viewMeta}</span>
        </div>

        <div className="lb-badges-summary-row">
          <div className="lb-badges-earned">
            <span className="lb-badges-count">{data.earnedCount}</span>
            <span className="lb-badges-of">of {data.totalCount} earned</span>
            <ProgressBar
              percent={earnedPercent}
              label="Badges earned"
              valueText={`${data.earnedCount} of ${data.totalCount}`}
            />
            <span className="lb-badges-points">
              +{formatNumber(data.pointsFromBadges)} points from badges
            </span>
          </div>

          <div className="lb-chip-row" role="group" aria-label="Filter badges">
            {filters.map((item) => (
              <button
                key={item.id}
                type="button"
                className="lb-chip"
                aria-pressed={filter === item.id}
                onClick={() => setFilter(item.id)}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>
      </header>

      <ul className="lb-badge-cards">
        {filteredItems.map((badge: BadgeItem) => {
          const progressPercent = badge.progress
            ? Math.round((badge.progress.current / badge.progress.total) * 100)
            : null;

          return (
            <li
              key={badge.id}
              className={cn("lb-badge-card", !badge.earned && "lb-badge-card-locked")}
            >
              <span className={cn("lb-badge-tier", `lb-tier-${badge.tier}`)}>
                {badge.tier}
              </span>
              <span
                className={cn(
                  "lb-badge-medallion",
                  badge.earned && "lb-badge-medallion-earned",
                  getBadgeRingClass(badge.ringTone)
                )}
                aria-hidden="true"
              >
                {badge.earned ? (
                  <Check size={28} strokeWidth={2.6} />
                ) : (
                  <Lock size={26} strokeWidth={1.8} />
                )}
              </span>
              <h4 className="lb-badge-card-name">{badge.name}</h4>
              <p className="lb-badge-card-desc">{badge.description}</p>
              <p
                className={cn(
                  "lb-badge-card-points",
                  badge.earned ? "lb-text-success" : "lb-badge-bonus-locked"
                )}
              >
                +{badge.bonus} points
              </p>
              {badge.earned ? (
                <p className="lb-badge-card-earned">{badge.earnedDate}</p>
              ) : (
                <div className="lb-badge-card-progress">
                  {badge.progress && progressPercent !== null ? (
                    <>
                      <ProgressBar
                        percent={progressPercent}
                        label={`${badge.name} progress`}
                        valueText={`${badge.progress.current} of ${badge.progress.total}`}
                        variant="thin-accent"
                      />
                      <div className="lb-badge-card-progress-meta">
                        <span className="lb-badge-card-ratio">
                          {badge.progress.current} / {badge.progress.total}
                        </span>
                        <span className="lb-badge-card-remaining">
                          {badge.remainingLabel}
                        </span>
                      </div>
                    </>
                  ) : null}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
