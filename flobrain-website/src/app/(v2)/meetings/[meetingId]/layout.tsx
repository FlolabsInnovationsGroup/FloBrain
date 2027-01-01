import type { ReactNode } from "react";

import { CallSessionProvider } from "@/components/v2/meetings/CallSessionProvider";

/** Shared by the join, waiting and room pages so the call token can pass between them. */
export default function MeetingLayout({ children }: { children: ReactNode }) {
  return <CallSessionProvider>{children}</CallSessionProvider>;
}
