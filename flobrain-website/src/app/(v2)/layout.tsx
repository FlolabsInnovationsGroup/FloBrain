"use client";

import { usePathname } from "next/navigation";
import { PageStructure } from "@/components/v2/PageStructure";
import { WorkspaceShell } from "@/components/v2/WorkspaceShell";
import { ChatSidebar } from "@/components/v2/chats/ChatSidebar";
import type { ReactNode } from "react";
import { ProjectLeftPanel } from "./leadership/projects/components/ProjectLeftPanel";
import { ProjectRightPanel } from "./leadership/projects/components/ProjectRightPanel";

export default function V2Layout({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  const showSidebars =
    pathname.startsWith("/leadership/projects") ||
    pathname.startsWith("/calendar") ||
    pathname.startsWith("/docs");

  // AI Chat and the Member Cockpit use the 1300x750 frame layout: their own
  // full-height sidebar, no top nav.
  const usesWorkspaceShell =
    pathname === "/chats" || pathname.startsWith("/chats/") || pathname === "/cockpit";
  if (usesWorkspaceShell) {
    return <WorkspaceShell sidebar={<ChatSidebar />}>{children}</WorkspaceShell>;
  }

  return (
    <PageStructure
      leftPanel={showSidebars ? <ProjectLeftPanel /> : undefined}
      rightPanel={showSidebars ? <ProjectRightPanel /> : undefined}
    >
      {children}
    </PageStructure>
  );
}
