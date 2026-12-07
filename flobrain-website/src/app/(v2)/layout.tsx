"use client";

import { usePathname } from "next/navigation";
import { PageStructure } from "@/components/v2/PageStructure";
import { WorkspaceShell } from "@/components/v2/WorkspaceShell";
import { ChatSidebar } from "@/components/v2/chats/ChatSidebar";
import type { ReactNode } from "react";

// The global V2 layout handles navigation, the top bar and quick-tools rail.
export default function V2Layout({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  // CHAT AI uses the 1300x750 frame layout: its own full-height sidebar, no top nav.
  // Flo-Chat (/chats) is person-to-person chat and stays in the global shell.
  const isChatAi = pathname === "/ai-buddies" || pathname.startsWith("/ai-buddies/");

  if (isChatAi) {
    return <WorkspaceShell sidebar={<ChatSidebar />}>{children}</WorkspaceShell>;
  }

  return <PageStructure>{children}</PageStructure>;
}
