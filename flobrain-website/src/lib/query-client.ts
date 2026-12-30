"use client";

import { QueryClient } from "@tanstack/react-query";

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 60 * 1000, // 1 minute
      },
    },
  });
}

let browserQueryClient: QueryClient | undefined;

export function getQueryClient(): QueryClient {
  if (typeof window === "undefined") {
    return makeQueryClient();
  }
  if (!browserQueryClient) {
    browserQueryClient = makeQueryClient();
  }
  return browserQueryClient;
}

/**
 * Forget everything loaded for the previous user: wallet, recognitions, profile
 * and every other query. Screens still on display go back to their loading
 * state at once, and answers to requests already under way are ignored.
 */
export function clearUserData({ refetch = false }: { refetch?: boolean } = {}) {
  const client = getQueryClient();
  client.removeQueries({ type: "inactive" });
  client.getMutationCache().clear();
  for (const query of client.getQueryCache().getAll()) query.reset();
  if (refetch) void client.refetchQueries({ type: "active" });
}
