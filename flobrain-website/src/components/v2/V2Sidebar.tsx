"use client";

import Link from "next/link";
import { SIDEBAR_NAV_ITEMS, isSidebarNavActive } from "./navigation";

type V2SidebarProps = {
  currentPath: string;
  onNavigate: (href: string) => void;
};

export function V2Sidebar({ currentPath, onNavigate }: V2SidebarProps) {
  return (
    <aside className="fb-v2-sidebar" aria-label="Sidebar">
      <nav className="fb-v2-sidebar-nav" aria-label="Primary">
        <ul className="fb-v2-sidebar-list">
          {SIDEBAR_NAV_ITEMS.map((item) => {
            const isActive = isSidebarNavActive(item.href, currentPath);
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  className={
                    item.emphasis
                      ? "fb-v2-sidebar-link fb-v2-sidebar-link-emphasis"
                      : "fb-v2-sidebar-link"
                  }
                  aria-label={item.lines ? item.label : undefined}
                  aria-current={isActive ? "page" : undefined}
                  prefetch
                  scroll={false}
                  onPointerDown={() => onNavigate(item.href)}
                >
                  {item.lines ? (
                    <span className="fb-v2-sidebar-lines">
                      {item.lines.map((line) => (
                        <span key={line}>{line}</span>
                      ))}
                    </span>
                  ) : (
                    item.label
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="fb-v2-sidebar-tools">
        <p className="fb-v2-sidebar-heading">TOOLS</p>
        <div className="fb-v2-sidebar-tool-split">
          <div className="fb-v2-sidebar-tool-col">
            <img
              className="fb-v2-icon"
              src="/v2/shell/tools-icons.svg"
              width={20}
              height={82}
              alt=""
            />
          </div>
          <div className="fb-v2-sidebar-tool-col" />
        </div>
        <div className="fb-v2-sidebar-footer">
          <Link href="/contact" className="fb-v2-sidebar-icon-link" aria-label="Help" title="Help">
            <img className="fb-v2-icon" src="/v2/shell/help.svg" width={24} height={24} alt="" />
          </Link>
          <Link
            href="/settings"
            className="fb-v2-sidebar-icon-link"
            aria-label="Settings"
            title="Settings"
          >
            <img
              className="fb-v2-icon"
              src="/v2/shell/settings.svg"
              width={24}
              height={24}
              alt=""
            />
          </Link>
        </div>
      </div>
    </aside>
  );
}
