"use client";

import { usePathname } from "next/navigation";
import { PageStructure } from "@/components/v2/PageStructure";
import { WorkspaceShell } from "@/components/v2/WorkspaceShell";
import { ChatSidebar } from "@/components/v2/chats/ChatSidebar";
import type { ReactNode } from "react";

// The global V2 layout handles navigation, the top bar and quick-tools rail.
export default function V2Layout({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  // CHAT AI ("intern ai chat" frame): the 1300x750 AI chat, with its own chat sidebar,
  // sits inside the portal's content area. Flo-Chat (/chats) is person-to-person chat.
  const isChatAi = pathname === "/ai-buddies" || pathname.startsWith("/ai-buddies/");

  return (
    <PageStructure>
      {isChatAi ? (
        <WorkspaceShell sidebar={<ChatSidebar />} embedded>
          {children}
        </WorkspaceShell>
      ) : (
        children
      )}
    </PageStructure>
  );
}
