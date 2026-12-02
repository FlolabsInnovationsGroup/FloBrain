"use client";

import { CircleHelp, Settings } from "lucide-react";
import Link from "next/link";
import { SiClaude, SiFigma, SiGithub } from "react-icons/si";
import { SIDEBAR_NAV_ITEMS, isSidebarNavActive } from "./navigation";

const TOOL_LINKS = [
  { label: "Figma", href: "https://www.figma.com", Icon: SiFigma },
  { label: "Claude", href: "https://claude.ai", Icon: SiClaude },
  { label: "GitHub", href: "https://github.com", Icon: SiGithub },
] as const;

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
                  className="fb-v2-sidebar-link"
                  aria-current={isActive ? "page" : undefined}
                  prefetch
                  scroll={false}
                  onPointerDown={() => onNavigate(item.href)}
                >
                  {item.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="fb-v2-sidebar-tools">
        <p className="fb-v2-sidebar-heading">TOOLS</p>
        <ul className="fb-v2-sidebar-tool-list">
          {TOOL_LINKS.map(({ label, href, Icon }) => (
            <li key={label}>
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                className="fb-v2-sidebar-icon-link"
                aria-label={`Open ${label}`}
                title={label}
              >
                <Icon size={16} aria-hidden="true" />
              </a>
            </li>
          ))}
        </ul>
      </div>

      <div className="fb-v2-sidebar-footer">
        <Link href="/contact" className="fb-v2-sidebar-icon-link" aria-label="Help" title="Help">
          <CircleHelp size={18} aria-hidden="true" />
        </Link>
        <Link
          href="/settings"
          className="fb-v2-sidebar-icon-link"
          aria-label="Settings"
          title="Settings"
        >
          <Settings size={18} aria-hidden="true" />
        </Link>
      </div>
    </aside>
  );
}
