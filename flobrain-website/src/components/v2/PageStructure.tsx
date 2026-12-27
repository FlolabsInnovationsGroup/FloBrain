
"use client";

import { Network, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { DashboardResultsHandle } from "./DashboardOverview";
import { LeadershipSearchContext } from "./LeadershipSearchContext";
import { LeadershipSearch, LeadershipToolbar } from "./LeadershipToolbar";
import {
  isPathActive,
  CREATE_ACTION_ITEMS,
  LEADERSHIP_NAV_ITEMS,
  SIDEBAR_NAV_ITEMS,
  isLeadershipNavActive,
  isLeadershipSection,
  isSidebarNavActive,
  showLeadershipSearch,
  workspaceTabLabel,
} from "./navigation";
import { V2RightRail } from "./V2RightRail";
import { V2Sidebar } from "./V2Sidebar";
import { V2TopBar } from "./V2TopBar";
import { EmailConfirmationBanner } from "@/components/auth/EmailConfirmationBanner";

export type PageStructureProps = {
  children?: ReactNode;
  /** Optional page column left of the center panel (e.g. meetings / chat on Projects). */
  leftPanel?: ReactNode;
  /** Optional page column right of the center panel, before the quick-tools rail. */
  rightPanel?: ReactNode;
};

/**
 * Shared FloBrain V2 shell:
 *   top bar (user + date, portal search, timer)
 *   sidebar nav | [left panel] | workspace tab + center panel | [right panel] | quick-tools rail
 */
export function PageStructure({ children, leftPanel, rightPanel }: PageStructureProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [pendingPath, setPendingPath] = useState<string | null>(null);
  const [seenPathname, setSeenPathname] = useState(pathname);
  const [searchQuery, setSearchQuery] = useState("");
  const resultsRef = useRef<DashboardResultsHandle>(null);
  const searchContext = useMemo(() => ({ query: searchQuery, resultsRef }), [searchQuery]);

  if (pathname !== seenPathname) {
    setSeenPathname(pathname);
    setPendingPath(null);
    setSearchQuery("");
  }

  const currentPath = pendingPath ?? pathname;
  // The leaderboard (/leaderboard and its view pages) is its own top-level screen: it renders its
  // blue view tabs and bordered frame inside the page content, so the shared
  // workspace tab and Leadership folder tabbar/Create actions must not appear there.
  const isLeaderboardRoute = isPathActive("/leaderboard", pathname);
  // Use the actual pathname (not pending) so the leadership tabs and search only
  // appear/disappear after navigation completes — prevents a content/nav mismatch.
  const showLeadershipNav = isLeadershipSection(pathname) && !isLeaderboardRoute;
  const showSearch = showLeadershipSearch(pathname);
  const tabLabel = workspaceTabLabel(pathname);
  const activeLabel =
    CREATE_ACTION_ITEMS.find((item) => isLeadershipNavActive(item.href, currentPath))?.label ??
    LEADERSHIP_NAV_ITEMS.find((item) => isLeadershipNavActive(item.href, currentPath))?.label ??
    SIDEBAR_NAV_ITEMS.find((item) => isSidebarNavActive(item.href, currentPath))?.label ??
    "FloBrain";

  useEffect(() => {
    for (const item of SIDEBAR_NAV_ITEMS) router.prefetch(item.href);
    for (const item of LEADERSHIP_NAV_ITEMS) router.prefetch(item.href);
    for (const item of CREATE_ACTION_ITEMS) router.prefetch(item.href);
  }, [router]);

  return (
    <div
      className="fb-v2-shell"
      data-left-panel={leftPanel ? "" : undefined}
      data-right-panel={rightPanel ? "" : undefined}
    >
      <V2TopBar />
      <V2Sidebar currentPath={currentPath} onNavigate={setPendingPath} />

      {leftPanel ? (
        <aside className="fb-v2-panel-left" data-slot="left-panel" aria-label="Left panel">
          {leftPanel}
        </aside>
      ) : null}

      <div className="fb-v2-workspace">
        {isLeaderboardRoute ? null : (
          <div className="fb-v2-workspace-tab">
            {showLeadershipNav ? <Network size={14} aria-hidden="true" /> : null}
            <span>{tabLabel}</span>
            <X size={12} aria-hidden="true" className="fb-v2-workspace-tab-close" />
          </div>
        )}

        <section
          className="fb-v2-center"
          aria-label={activeLabel}
          data-workspace-tab={isLeaderboardRoute ? "hidden" : undefined}
          style={
            pathname === "/intern-dashboard" || pathname === "/tasks"
              ? { background: "#101116" }
              : undefined
          }
        >
          <h1 className="sr-only">{activeLabel}</h1>
          {showLeadershipNav ? (
            <div className="fb-v2-tabbar">
              <nav className="fb-v2-leadership-nav" aria-label="Leadership">
                <ul className="fb-v2-leadership-nav-list">
                  {LEADERSHIP_NAV_ITEMS.map((item) => {
                    const isActive = isLeadershipNavActive(item.href, currentPath);
                    return (
                      <li key={item.href}>
                        <Link
                          href={item.href}
                          className="fb-v2-sub-link"
                          aria-current={isActive ? "page" : undefined}
                          prefetch
                          scroll={false}
                          onPointerDown={() => setPendingPath(item.href)}
                        >
                          {item.label}
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </nav>
              <div className="fb-v2-actions" data-slot="actions">
                <LeadershipToolbar pathname={currentPath} />
              </div>
            </div>
          ) : null}
          <div className="fb-v2-content" data-slot="content">
            <EmailConfirmationBanner />
            {showLeadershipNav && showSearch ? (
              <LeadershipSearch
                value={searchQuery}
                onChange={setSearchQuery}
                onSubmit={() => resultsRef.current?.jumpToMatch()}
              />
            ) : null}
            <LeadershipSearchContext.Provider value={searchContext}>
              {children}
            </LeadershipSearchContext.Provider>
          </div>
        </section>
      </div>

      {rightPanel ? (
        <aside className="fb-v2-panel-right" data-slot="right-panel" aria-label="Right panel">
          {rightPanel}
        </aside>
      ) : null}

      <V2RightRail />
    </div>
  );
}