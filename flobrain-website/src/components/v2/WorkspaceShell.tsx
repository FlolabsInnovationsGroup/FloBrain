import type { ReactNode } from "react";
import "./WorkspaceShell.css";

type WorkspaceShellProps = {
  sidebar: ReactNode;
  children: ReactNode;
  /** Fill the V2 portal's content area instead of the whole window (CHAT AI). */
  embedded?: boolean;
};

/**
 * Layout from the 1300x750 frames (AI Chat and Member Cockpit): a 240px sidebar and
 * one rounded main panel. At 1300x750 the panel is 1044x718.
 */
export function WorkspaceShell({ sidebar, children, embedded = false }: WorkspaceShellProps) {
  return (
    <div className={embedded ? "fb-v2-ws fb-v2-ws--embedded" : "fb-v2-ws"}>
      <aside className="fb-v2-ws-sidebar">{sidebar}</aside>
      <main className="fb-v2-ws-main">{children}</main>
    </div>
  );
}
