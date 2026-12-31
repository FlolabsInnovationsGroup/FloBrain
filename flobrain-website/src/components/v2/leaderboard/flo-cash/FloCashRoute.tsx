"use client";

import { useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ErrorBlock, LoadingBlock } from "@/components/v2/leadership/dashboard/QueryStates";
import { apiErrorMessage } from "@/lib/api/common";
import { fetchFloCash, redeemMerch, rewardsKeys } from "@/lib/api/rewards";

import { formatFloCash } from "../format";
import { LeaderboardView } from "../LeaderboardView";
import type { MerchItem } from "../types";
import { FloCashScreen } from "./FloCashScreen";

/** Loads the wallet (GET /api/flo-cash/) and redeems merch for FloCashScreen. */
export function FloCashRoute() {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: rewardsKeys.floCash, queryFn: fetchFloCash });
  // isPending only changes on the next render, too late for a double click.
  const redeemingRef = useRef(false);
  const redeem = useMutation({
    mutationFn: (item: MerchItem) => redeemMerch(item.id),
    // Refetch after a failure too: the usual cause is a stale balance or stock.
    onSettled: () => {
      redeemingRef.current = false;
      return queryClient.invalidateQueries({ queryKey: rewardsKeys.floCash });
    },
  });

  if (!query.data) {
    return (
      <LeaderboardView title="Flo-Cash" columns="wallet">
        {query.isError ? (
          <ErrorBlock
            error={query.error}
            onRetry={() => void query.refetch()}
            noPermission={{ title: "No access", description: "You can't see this wallet." }}
          />
        ) : (
          <LoadingBlock label="Loading your wallet" />
        )}
      </LeaderboardView>
    );
  }

  const handleRedeem = (item: MerchItem) => {
    if (redeemingRef.current) return;
    if (window.confirm(`Redeem ${item.name} for ${formatFloCash(item.price)}?`)) {
      redeemingRef.current = true;
      redeem.mutate(item);
    }
  };

  return (
    <FloCashScreen
      data={query.data}
      onRedeem={handleRedeem}
      redeeming={redeem.isPending}
      redeemed={redeem.isSuccess ? redeem.variables.name : undefined}
      redeemError={
        redeem.isError
          ? apiErrorMessage(redeem.error, "The item could not be redeemed.")
          : undefined
      }
    />
  );
}
