import type { ReactNode } from "react";
import "./WorkspaceShell.css";

type WorkspaceShellProps = {
  sidebar: ReactNode;
  children: ReactNode;
};

/**
 * Full-height V2 layout from the 1300x750 frames (AI Chat and Member Cockpit):
 * a 240px sidebar that holds all navigation, and one rounded main panel.
 * At 1300x750 the panel is 1044x718.
 */
export function WorkspaceShell({ sidebar, children }: WorkspaceShellProps) {
  return (
    <div className="fb-v2-ws">
      <aside className="fb-v2-ws-sidebar">{sidebar}</aside>
      <main className="fb-v2-ws-main">{children}</main>
    </div>
  );
}
