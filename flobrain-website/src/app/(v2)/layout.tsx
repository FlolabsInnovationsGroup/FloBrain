import { PageStructure } from "@/components/v2/PageStructure";
import type { ReactNode } from "react";

// The global V2 layout (top bar timer, sidebar nav, quick-tools rail) replaces the old
// LeadershipLeftSidebar / LeadershipRightSidebar columns, so no route adds side panels.
export default function V2Layout({ children }: { children: ReactNode }) {
  return <PageStructure>{children}</PageStructure>;
}
