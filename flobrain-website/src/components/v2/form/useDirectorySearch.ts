"use client";

import { useEffect, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { fetchUserDirectory, usersKeys, type DirectoryQuery, type DirectoryUserApi } from "@/lib/api/users";

export const DIRECTORY_SEARCH_DEBOUNCE_MS = 300;
export const DIRECTORY_PAGE_SIZE = 50;

/** Returns `value` once it has stopped changing for `delay` ms. */
export function useDebouncedValue<T>(value: T, delay = DIRECTORY_SEARCH_DEBOUNCE_MS): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

type DirectorySearchOptions = {
  teamId?: number;
  enabled?: boolean;
};

/**
 * People picker data: GET /api/users/ with a debounced search term.
 * The backend decides who the caller may see.
 */
export function useDirectorySearch(search: string, { teamId, enabled = true }: DirectorySearchOptions = {}) {
  const debounced = useDebouncedValue(search.trim().slice(0, 100));
  const query: DirectoryQuery = { page_size: DIRECTORY_PAGE_SIZE };
  if (debounced) query.search = debounced;
  if (teamId !== undefined) query.team_id = teamId;

  const result = useQuery({
    queryKey: usersKeys.directory(query),
    queryFn: () => fetchUserDirectory(query),
    enabled,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  });

  const users: DirectoryUserApi[] = result.data?.results ?? [];
  return {
    users,
    isLoading: result.isFetching,
    isError: result.isError,
    error: result.error,
    /** True while the typed text hasn't been searched yet. */
    isDebouncing: debounced !== search.trim().slice(0, 100),
  };
}
