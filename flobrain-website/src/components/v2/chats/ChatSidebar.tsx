"use client";

import Link from "next/link";
import type React from "react";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  ChevronDown,
  CircleHelp,
  Hand,
  LayoutGrid,
  MessageCircle,
  Plus,
  Search,
  Users,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { fetchChats, fetchProfileName, v2Keys } from "@/lib/v2-api";
import { sortChatsNewestFirst } from "./chatTime";
import "./ChatViews.css";

const NAV_ITEMS = [
  { label: "Chats", href: "/chats", icon: MessageCircle },
  { label: "Team rooms", href: "/chats/rooms", icon: Users },
  { label: "Quick prompts", href: "/chats/prompts", icon: LayoutGrid },
] as const;

/**
 * Matches the frames: on /chats only "New chat" is highlighted; "Chats" is active
 * for saved chats and document chats.
 */
export function isChatNavActive(href: string, pathname: string): boolean {
  if (href === "/chats") {
    return (
      pathname.startsWith("/chats/") &&
      !pathname.startsWith("/chats/rooms") &&
      !pathname.startsWith("/chats/prompts")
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
      <li className="fb-v2-chat-eyebrow">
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
    recentStatus = <li className="fb-v2-chat-eyebrow">Couldn&apos;t load chats</li>;
  } else if (recent.length === 0) {
    recentStatus = (
      <li className="fb-v2-chat-eyebrow">{normalized ? "No chats match" : "No chats yet"}</li>
    );
  }

  return (
    <div className="fb-v2-chat-sidebar">
      <Link href="/chats" className="fb-v2-chat-brand" aria-label="FloBrain">
        <Hand size={24} aria-hidden="true" />
      </Link>

      <nav className="fb-v2-chat-nav" aria-label="Chat">
        <Link
          href="/chats"
          className="fb-v2-chat-nav-link fb-v2-chat-new"
          aria-current={pathname === "/chats" ? "page" : undefined}
        >
          <Plus size={16} aria-hidden="true" />
          New chat
        </Link>
        {NAV_ITEMS.map(({ label, href, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className="fb-v2-chat-nav-link"
            aria-current={isChatNavActive(href, pathname) ? "page" : undefined}
          >
            <Icon size={16} aria-hidden="true" />
            {label}
          </Link>
        ))}
      </nav>

      <hr className="fb-v2-chat-rule" />

      <section aria-labelledby="fb-v2-chat-recent-label">
        <p id="fb-v2-chat-recent-label" className="fb-v2-chat-eyebrow">
          Recent chats
        </p>
        <ul className="fb-v2-chat-recent">
          {recent.map((chat) => (
            <li key={chat.id}>
              <Link
                href={`/chats/${chat.id}`}
                className="fb-v2-chat-nav-link"
                aria-current={pathname === `/chats/${chat.id}` ? "page" : undefined}
              >
                {chat.title}
              </Link>
            </li>
          ))}
          {recentStatus}
        </ul>
      </section>

      <label className="fb-v2-chat-search">
        <Search size={16} aria-hidden="true" />
        <span className="sr-only">Search chats</span>
        <input
          type="search"
          placeholder="Search chats"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </label>

      <div className="fb-v2-chat-sidebar-footer">
        <button type="button" className="fb-v2-chat-nav-link">
          <CircleHelp size={16} aria-hidden="true" />
          Help &amp; shortcuts
        </button>
        <div className="fb-v2-chat-profile">
          <div>
            <p className="fb-v2-chat-profile-name">
              {profileQuery.data?.fullName || (isAuthenticated ? "Your account" : "Guest")}
            </p>
            <p className="fb-v2-chat-profile-plan">
              {isAuthenticated ? "Signed in" : "Not signed in"}
            </p>
          </div>
          <ChevronDown size={16} aria-hidden="true" />
        </div>
      </div>
    </div>
  );
}
