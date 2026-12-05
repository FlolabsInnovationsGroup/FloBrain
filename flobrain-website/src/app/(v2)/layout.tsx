
"use client";

import { usePathname } from "next/navigation";
import { PageStructure } from "@/components/v2/PageStructure";
import { WorkspaceShell } from "@/components/v2/WorkspaceShell";
import { ChatSidebar } from "@/components/v2/chats/ChatSidebar";
import type { ReactNode } from "react";

// The global V2 layout handles navigation, the top bar and quick-tools rail.
export default function V2Layout({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  // AI Chat uses its own full-height sidebar without the standard top navigation.
  const isChat = pathname === "/chats" || pathname.startsWith("/chats/");

  if (isChat) {
    return <WorkspaceShell sidebar={<ChatSidebar />}>{children}</WorkspaceShell>;
  }

  return <PageStructure>{children}</PageStructure>;
}