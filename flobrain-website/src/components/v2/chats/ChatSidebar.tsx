"use client";

import Link from "next/link";
import type React from "react";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  Calendar,
  CheckSquare,
  ChevronDown,
  CircleHelp,
  Clock,
  FileText,
  Hand,
  House,
  LayoutGrid,
  Lock,
  MessageSquare,
  Plus,
  Search,
  Users,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { fetchChats, fetchProfileName, v2Keys } from "@/lib/v2-api";
import { sortChatsNewestFirst } from "./chatTime";
import "./ChatViews.css";

const NAV_ITEMS = [
  { label: "Chats", href: "/ai-buddies", icon: MessageSquare },
  { label: "Team rooms", href: "/ai-buddies/rooms", icon: Users },
  { label: "Quick prompts", href: "/ai-buddies/prompts", icon: LayoutGrid },
] as const;

/** The sidebar replaces the V2 top nav on these frames, so it links to every module. */
const WORKSPACE_ITEMS = [
  { label: "Cockpit", href: "/cockpit", icon: House },
  { label: "Tasks", href: "/tasks", icon: CheckSquare },
  { label: "Docs", href: "/docs", icon: FileText },
  { label: "Calendar", href: "/calendar", icon: Calendar },
  { label: "Time", href: "/time", icon: Clock },
  { label: "Vault", href: "/vault", icon: Lock },
] as const;

/**
 * Matches the frames: on /ai-buddies only "New chat" is highlighted; "Chats" is active
 * for saved chats and document chats.
 */
export function isChatNavActive(href: string, pathname: string): boolean {
  if (href === "/ai-buddies") {
    return (
      pathname.startsWith("/ai-buddies/") &&
      !pathname.startsWith("/ai-buddies/rooms") &&
      !pathname.startsWith("/ai-buddies/prompts")
    );
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function ChatSidebar() {
  const pathname = usePathname();
  const [query, setQuery] = useState("");
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const chatsQuery = useQuery({
    queryKey: v2Keys.chats,
    queryFn: fetchChats,
    enabled: isAuthenticated,
  });
  const profileQuery = useQuery({
    queryKey: v2Keys.profile,
    queryFn: fetchProfileName,
    enabled: isAuthenticated,
  });
  const normalized = query.trim().toLowerCase();
  const chats = sortChatsNewestFirst(chatsQuery.data ?? []);
  const recent = normalized
    ? chats.filter((chat) => chat.title.toLowerCase().includes(normalized))
    : chats;

  let recentStatus: React.ReactNode = null;
  if (!authLoading && !isAuthenticated) {
    recentStatus = (
      <li className="fb-v2-chat-recent-note">
        <Link href="/signin" className="fb-v2-chat-inline-link">
          Sign in
        </Link>{" "}
        to see your chats
      </li>
    );
  } else if (chatsQuery.isLoading || authLoading) {
    recentStatus = (
      <li aria-busy="true">
        <div className="fb-v2-chat-skeleton fb-v2-chat-skeleton-line animate-pulse" />
      </li>
    );
  } else if (chatsQuery.isError) {
    recentStatus = <li className="fb-v2-chat-recent-note">Couldn&apos;t load chats</li>;
  } else if (recent.length === 0) {
    recentStatus = (
      <li className="fb-v2-chat-recent-note">{normalized ? "No chats match" : "No chats yet"}</li>
    );
  }

  return (
    <div className="fb-v2-chat-sidebar">
      <Link href="/ai-buddies" className="fb-v2-chat-brand" aria-label="FloBrain">
        <Hand size={22} strokeWidth={1.75} aria-hidden="true" />
      </Link>

      <Link
        href="/ai-buddies"
        className="fb-v2-chat-nav-link fb-v2-chat-new"
        aria-current={pathname === "/ai-buddies" ? "page" : undefined}
      >
        <Plus size={16} strokeWidth={1.75} aria-hidden="true" />
        New chat
      </Link>

      <nav className="fb-v2-chat-group" aria-labelledby="fb-v2-chat-ai-label">
        <p id="fb-v2-chat-ai-label" className="fb-v2-chat-eyebrow">
          AI Chat
        </p>
        {NAV_ITEMS.map(({ label, href, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className="fb-v2-chat-nav-link"
            aria-current={isChatNavActive(href, pathname) ? "page" : undefined}
          >
            <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
            {label}
          </Link>
        ))}
      </nav>

      <hr className="fb-v2-chat-rule" />

      <nav className="fb-v2-chat-group" aria-labelledby="fb-v2-chat-ws-label">
        <p id="fb-v2-chat-ws-label" className="fb-v2-chat-eyebrow">
          Workspace
        </p>
        {WORKSPACE_ITEMS.map(({ label, href, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className="fb-v2-chat-nav-link"
            aria-current={pathname === href || pathname.startsWith(`${href}/`) ? "page" : undefined}
          >
            <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
            {label}
          </Link>
        ))}
      </nav>

      <hr className="fb-v2-chat-rule" />

      <section
        className="fb-v2-chat-group fb-v2-chat-recent-section"
        aria-labelledby="fb-v2-chat-recent-label"
      >
        <p id="fb-v2-chat-recent-label" className="fb-v2-chat-eyebrow">
          Recent chats
        </p>
        <ul className="fb-v2-chat-recent">
          {recent.map((chat) => (
            <li key={chat.id}>
              <Link
                href={`/ai-buddies/${chat.id}`}
                className="fb-v2-chat-nav-link fb-v2-chat-nav-small"
                aria-current={pathname === `/ai-buddies/${chat.id}` ? "page" : undefined}
              >
                {chat.title}
              </Link>
            </li>
          ))}
          {recentStatus}
        </ul>
        <label className="fb-v2-chat-search">
          <Search size={16} strokeWidth={1.75} aria-hidden="true" />
          <span className="sr-only">Search chats</span>
          <input
            type="search"
            placeholder="Search chats"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
      </section>

      <div className="fb-v2-chat-sidebar-footer">
        <button type="button" className="fb-v2-chat-nav-link fb-v2-chat-nav-small">
          <CircleHelp size={16} strokeWidth={1.75} aria-hidden="true" />
          Help &amp; shortcuts
        </button>
        <hr className="fb-v2-chat-rule" />
        <div className="fb-v2-chat-profile">
          <span className="fb-v2-chat-profile-text">
            <span className="fb-v2-chat-profile-name">
              {profileQuery.data?.fullName || (isAuthenticated ? "Your account" : "Guest")}
            </span>
            <span className="fb-v2-chat-profile-plan">
              {isAuthenticated ? "Signed in" : "Not signed in"}
            </span>
          </span>
          <ChevronDown size={16} strokeWidth={1.75} aria-hidden="true" />
        </div>
      </div>
    </div>
  );
}
