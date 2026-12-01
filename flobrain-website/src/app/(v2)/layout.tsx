"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { PageStructure } from "@/components/v2/PageStructure";
import { showShellSidebars } from "@/components/v2/navigation";
import { LeadershipLeftSidebar } from "@/components/v2/sidebars/LeadershipLeftSidebar";
import { LeadershipRightSidebar } from "@/components/v2/sidebars/LeadershipRightSidebar";

/**
 * Shared V2 shell for every (v2) route. Because this layout persists across
 * client navigations, the sidebars mount once and keep their state while
 * moving between Leadership tabs (and Calendar / Docs). Pages render only
 * their own content into `children`.
 */
export default function V2Layout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const showSidebars = showShellSidebars(pathname);

  return (
    <PageStructure
      leftPanel={showSidebars ? <LeadershipLeftSidebar /> : undefined}
      rightPanel={showSidebars ? <LeadershipRightSidebar /> : undefined}
    >
      {children}
    </PageStructure>
  );
}
