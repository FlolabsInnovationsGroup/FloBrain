"use client";

import { useEffect, useMemo, useState } from "react";
import {
  ArrowUpRight,
  ChevronDown,
  CircleAlert,
  FileText,
} from "lucide-react";
import { apiClient } from "@/lib/axios";

type SortOrder = "asc" | "desc";

type Masterclass = {
  id: string;
  title: string;
  notionUrl: string;
};

type ApiMasterclass = {
  notion_id: string;
  name: string;
  url: string;
};

type MasterclassApiResponse = {
  results: ApiMasterclass[];
  pagination?: {
    page?: number;
    total_pages?: number;
    total_count?: number;
  };
};

const SKELETON_ROWS = [
  { title: "w-[28%]", link: "w-[72px]" },
  { title: "w-[28%]", link: "w-[72px]" },
  { title: "w-[32%]", link: "w-[72px]" },
  { title: "w-[28%]", link: "w-[72px]" },
  { title: "w-[28%]", link: "w-[72px]" },
];

/** Masterclass list for the top-level /masterclass route. */
export function MasterclassOverview() {
  const [sortOrder, setSortOrder] = useState<SortOrder>("asc");
  const [items, setItems] = useState<Masterclass[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    let isMounted = true;

    const fetchMasterclasses = async () => {
      try {
        setIsLoading(true);
        setIsError(false);

        const response = await apiClient.get<MasterclassApiResponse>(
          "/api/masterclasses/"
        );

        if (!isMounted) return;

        const masterclasses = (response.data.results ?? []).map((item) => ({
          id: item.notion_id,
          title: item.name,
          notionUrl: item.url,
        }));

        setItems(masterclasses);
      } catch (error) {
        console.error("Failed to fetch masterclasses:", error);

        if (isMounted) {
          setIsError(true);
          setItems([]);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    fetchMasterclasses();

    return () => {
      isMounted = false;
    };
  }, []);

  const sortedMasterclasses = useMemo(
    () =>
      [...items].sort((a, b) =>
        sortOrder === "asc"
          ? a.title.localeCompare(b.title)
          : b.title.localeCompare(a.title)
      ),
    [items, sortOrder]
  );

  const count = isError ? 0 : items.length;
  const isEmpty = !isLoading && !isError && items.length === 0;
  const showTable = isLoading || (!isError && !isEmpty);
  const showSort = isLoading || showTable;

  return (
    <main className="flex h-full w-full flex-col p-5 sm:p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--fb-v2-heading)]">
          Masterclasses
        </h1>
        <p className="mt-1 text-sm text-[var(--fb-v2-text-muted)]">
          Masterclasses assigned to you. Each one opens in Notion
        </p>
      </div>

      <div className="mb-4 mt-6 flex flex-wrap items-center justify-between gap-3">
        <p className="text-xl text-[var(--fb-v2-text-muted)]">
          {count} Masterclasses
        </p>

        {showSort && (
          <div className="flex items-center gap-2 text-[13px] text-[var(--fb-v2-text-muted)]">
            <span>Sort by</span>

            <label className="relative inline-flex items-center">
              <select
                aria-label="Sort masterclasses"
                value={sortOrder}
                disabled={isLoading}
                onChange={(event) =>
                  setSortOrder(event.target.value as SortOrder)
                }
                className="h-9 min-w-[110px] appearance-none rounded-[5px] border border-[var(--fb-v2-input-border)] bg-[var(--fb-v2-input-bg)] py-1.5 pl-3 pr-8 text-[13px] text-[var(--fb-v2-text)] outline-none transition-colors hover:border-[var(--fb-v2-border)] focus-visible:border-[var(--fb-v2-focus-ring)] focus-visible:ring-2 focus-visible:ring-[var(--fb-v2-accent-subtle)] disabled:cursor-not-allowed disabled:opacity-60 [&>option]:bg-[var(--fb-v2-input-bg)] [&>option]:text-[var(--fb-v2-text)]"
              >
                <option value="asc">Title (A-Z)</option>
                <option value="desc">Title (Z-A)</option>
              </select>

              <ChevronDown
                className="pointer-events-none absolute right-2.5 text-[var(--fb-v2-text-muted)]"
                size={14}
                strokeWidth={2}
                aria-hidden="true"
              />
            </label>
          </div>
        )}
      </div>

      {showTable && (
        <div
          className="overflow-x-auto rounded-[22px] border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface)]"
          aria-busy={isLoading}
        >
          <table className="w-full table-fixed border-collapse text-left text-[13px]">
            <caption className="sr-only">
              Masterclasses and their Notion pages
            </caption>

            <colgroup>
              <col />
              <col className="w-[200px]" />
            </colgroup>

            <thead className="bg-[var(--fb-v2-surface-raised)] text-xl font-medium uppercase tracking-wide text-[var(--fb-v2-text-muted)]">
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">
                  Title
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Notion Page
                </th>
              </tr>
            </thead>

            <tbody className="divide-y divide-[var(--fb-v2-divider)]">
              {isLoading
                ? SKELETON_ROWS.map((row, index) => (
                    <tr key={index} className="h-14">
                      <td className="px-4">
                        <div
                          className={`h-2 animate-pulse rounded-full bg-[var(--fb-v2-border)] ${row.title}`}
                        />
                      </td>
                      <td className="px-4">
                        <div
                          className={`h-2 animate-pulse rounded-full bg-[var(--fb-v2-border)] ${row.link}`}
                        />
                      </td>
                    </tr>
                  ))
                : sortedMasterclasses.map((masterclass) => (
                    <tr
                      key={masterclass.id}
                      className="h-14 transition-colors hover:bg-[var(--fb-v2-page-bg)]"
                    >
                      <td className="break-words px-4 font-medium text-[var(--fb-v2-heading)]">
                        {masterclass.title}
                      </td>

                      <td className="px-4">
                        {masterclass.notionUrl ? (
                          <a
                            href={masterclass.notionUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 font-medium text-[var(--fb-masterclass-notion-link)] hover:underline"
                          >
                            Open in Notion
                            <ArrowUpRight
                              size={14}
                              strokeWidth={2}
                              aria-hidden="true"
                            />
                          </a>
                        ) : (
                          <span className="text-[var(--fb-v2-text-muted)]">
                            Link unavailable
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
      )}

      {isEmpty && (
        <StateCard
          icon={<FileText size={20} strokeWidth={1.75} aria-hidden="true" />}
          title="No masterclasses assigned to you yet"
          description="When a masterclass is assigned to you, it will show up here with a link to its Notion page"
        />
      )}

      {isError && (
        <StateCard
          role="alert"
          icon={
            <CircleAlert size={20} strokeWidth={1.75} aria-hidden="true" />
          }
          title="We couldn't load your masterclasses"
          description="Something went wrong while getting them from Notion. Check your connection and try again."
        />
      )}
    </main>
  );
}

function StateCard({
  icon,
  title,
  description,
  role,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  role?: "alert";
}) {
  return (
    <div
      role={role}
      className="flex min-h-[340px] flex-1 flex-col items-center justify-center gap-1 rounded-xl border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface-raised)] px-6 py-10 text-center"
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-[var(--fb-v2-accent-subtle)] text-[var(--fb-masterclass-notion-link)]">
        {icon}
      </div>

      <h2 className="text-sm font-semibold text-[var(--fb-v2-heading)]">
        {title}
      </h2>

      <p className="max-w-[420px] text-[12px] leading-relaxed text-[var(--fb-v2-text-muted)]">
        {description}
      </p>
    </div>
  );
}