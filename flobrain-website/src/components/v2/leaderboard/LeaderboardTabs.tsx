"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { isPathActive } from "../navigation";

export const LEADERBOARD_TABS = [
  { label: "Overview", href: "/leaderboard" },
  { label: "Rankings", href: "/leaderboard/rankings" },
  { label: "Badges", href: "/leaderboard/badges" },
  { label: "Challenges", href: "/leaderboard/challenges" },
  { label: "Flo-Cash", href: "/leaderboard/flo-cash" },
  { label: "Recognition", href: "/leaderboard/recognition" },
] as const;

/** Overview is only its own route; every other tab also covers its nested pages. */
export function isLeaderboardTabActive(href: string, pathname: string): boolean {
  if (href === "/leaderboard") return pathname === "/leaderboard";
  return isPathActive(href, pathname);
}

/** Blue view tabs shared by every Leaderboard page. */
export function LeaderboardTabs() {
  const pathname = usePathname();

  return (
    <nav className="lb-tabs" aria-label="Leaderboard views">
      {LEADERBOARD_TABS.map((tab) => (
        <Link
          key={tab.href}
          href={tab.href}
          className="lb-tab"
          aria-current={isLeaderboardTabActive(tab.href, pathname) ? "page" : undefined}
          scroll={false}
        >
          {tab.label}
        </Link>
      ))}
    </nav>
  );
}
