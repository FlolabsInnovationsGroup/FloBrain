"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  BookOpen,
  ClipboardList,
  FileText,
  Lightbulb,
  Search,
} from "lucide-react";

import { ChatScreen } from "./ChatScreen";
import type { PromptCategory } from "./chatTypes";
import { quickPromptFilters } from "./mockChats";
import { useChatSession } from "./useChatSession";

import {
  fetchQuickPrompts,
  v2Keys,
  type QuickPromptApi,
} from "@/lib/v2-api";

type FilterValue = (typeof quickPromptFilters)[number]["value"];

const CATEGORY_ICONS: Record<PromptCategory, typeof FileText> = {
  summarize: FileText,
  ideas: Lightbulb,
  writing: BookOpen,
  planning: ClipboardList,
};

export function filterQuickPrompts(
  prompts: QuickPromptApi[],
  filter: FilterValue,
  query: string,
) {
  const normalized = query.trim().toLowerCase();

  return prompts.filter((prompt) => {
    if (filter !== "all" && prompt.category !== filter) {
      return false;
    }

    if (!normalized) {
      return true;
    }

    return `${prompt.title} ${prompt.description}`
      .toLowerCase()
      .includes(normalized);
  });
}

export function QuickPromptsScreen() {
  const [filter, setFilter] = useState<FilterValue>("all");
  const [query, setQuery] = useState("");

  const {
    data: allPrompts = [],
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: v2Keys.quickPrompts,
    queryFn: fetchQuickPrompts,
  });

  const prompts = filterQuickPrompts(allPrompts, filter, query);

  // Typing here starts a real chat, like New chat.
  const session = useChatSession();

  return (
    <ChatScreen
      title="Quick prompts"
      subtitle="A little help getting started"
      session={session}
      renderWelcome={() => (
        <>
          <p className="fb-v2-chat-lede">
            Choose a prompt, add your details, and make it yours.
          </p>

          <label className="fb-v2-chat-prompt-search">
            <Search size={16} aria-hidden="true" />
            <span className="sr-only">Search prompts</span>
            <input
              type="search"
              placeholder="Search prompts"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>

          <div
            className="fb-v2-chat-chips"
            role="group"
            aria-label="Prompt categories"
          >
            {quickPromptFilters.map((option) => (
              <button
                key={option.value}
                type="button"
                className="fb-v2-chat-chip"
                aria-pressed={filter === option.value}
                onClick={() => setFilter(option.value)}
              >
                {option.label}
              </button>
            ))}
          </div>

          {isLoading ? (
            <p className="fb-v2-chat-empty" role="status">
              Loading prompts...
            </p>
          ) : isError ? (
            <div className="fb-v2-chat-empty" role="alert">
              <p>Unable to load prompts. Please try again.</p>
              <button type="button" onClick={() => refetch()}>
                Try again
              </button>
            </div>
          ) : prompts.length > 0 ? (
            <div className="fb-v2-chat-cards fb-v2-chat-cards-2">
              {prompts.map((prompt) => {
                const Icon = CATEGORY_ICONS[prompt.category];

                return (
                  <Link
                    key={prompt.id}
                    href={`/ai-buddies?prompt=${encodeURIComponent(
                      prompt.prompt,
                    )}`}
                    className="fb-v2-chat-card fb-v2-chat-card-lg"
                  >
                    <span className="fb-v2-chat-card-top">
                      <span className="fb-v2-chat-card-tag">
                        <Icon size={16} aria-hidden="true" />
                        {prompt.category}
                      </span>
                      <ArrowRight size={14} aria-hidden="true" />
                    </span>

                    <span className="fb-v2-chat-card-title">
                      {prompt.title}
                    </span>

                    <span className="fb-v2-chat-card-text">
                      {prompt.description}
                    </span>
                  </Link>
                );
              })}
            </div>
          ) : (
            <p className="fb-v2-chat-empty">
              {allPrompts.length === 0
                ? "No quick prompts are available yet."
                : "No prompts match your search."}
            </p>
          )}
        </>
      )}
    />
  );
}