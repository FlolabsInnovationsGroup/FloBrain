/**
 * Flo Cash and peer recognition (backend rewards app).
 *
 * GET  /api/flo-cash/?page=&page_size=      balance, ledger page and merch in stock
 * POST /api/flo-cash/redeem/                {item_id}
 * GET  /api/recognitions/?page=&page_size=  wall, your totals, most recognised
 * POST /api/recognitions/                   {nominee_id, category, title, message}
 */

import type { AvatarTone } from "@/components/v2/leaderboard/mockData";
import type {
  FloCashData,
  Recognition,
  RecognitionCategory,
  RecognitionData,
  RecognitionLeader,
} from "@/components/v2/leaderboard/types";

import { apiClient } from "../axios";
import type { PaginationMeta } from "./common";

/** Backend limits (rewards/serializers.py). */
export const RECOGNITION_TITLE_MAX = 100;
export const RECOGNITION_MESSAGE_MAX = 500;

/** Largest page the backend serves. */
const PAGE_SIZE = 100;

export const rewardsKeys = {
  floCash: ["rewards", "flo-cash"] as const,
  recognitions: ["rewards", "recognitions"] as const,
};

type FloCashApi = FloCashData & { pagination: PaginationMeta };

type PersonApi = { id: string; name: string; initials: string };
type RecognitionApi = Omit<Recognition, "recipient"> & {
  recipient: PersonApi & { isYou: boolean };
};
type RecognitionsApi = Omit<RecognitionData, "recognitions" | "mostRecognised"> & {
  recognitions: RecognitionApi[];
  mostRecognised: (PersonApi & { count: number })[];
  pagination: PaginationMeta;
};

export type NominationPayload = {
  nominee_id: string;
  category: RecognitionCategory;
  title: string;
  message: string;
};

export type NominationResult = {
  status: "pending" | "approved";
  nominationsLeftThisWeek: number;
};

const TONES: readonly AvatarTone[] = [
  "teal",
  "pink",
  "orange",
  "purple",
  "lilac",
  "green",
  "blue",
  "yellow",
];

/** A person keeps the same avatar colour everywhere. */
export function toneFor(id: string): AvatarTone {
  let sum = 0;
  for (const char of id) sum += char.charCodeAt(0);
  return TONES[sum % TONES.length];
}

/** ISO timestamp -> the viewer's calendar day (YYYY-MM-DD), as the screens expect. */
function toLocalDay(timestamp: string): string {
  const date = new Date(timestamp);
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/** The wallet with its whole history (the screen filters and expands it client-side). */
export async function fetchFloCash(): Promise<FloCashData> {
  const load = async (page: number) =>
    (
      await apiClient.get<FloCashApi>("/api/flo-cash/", {
        params: { page, page_size: PAGE_SIZE },
      })
    ).data;

  const first = await load(1);
  const transactions = [...first.transactions];
  for (let page = 2; page <= first.pagination.total_pages; page += 1) {
    transactions.push(...(await load(page)).transactions);
  }
  return {
    balance: first.balance,
    earnedThisTerm: first.earnedThisTerm,
    transactions: transactions.map((row) => ({ ...row, date: toLocalDay(row.date) })),
    // Admins type the category by hand, so "Apparel" must match the "apparel" filter.
    merch: first.merch.map((item) => ({ ...item, category: item.category.trim().toLowerCase() })),
  };
}

export async function redeemMerch(itemId: string): Promise<{ balance: number }> {
  const { data } = await apiClient.post<{ balance: number }>("/api/flo-cash/redeem/", {
    item_id: itemId,
  });
  return data;
}

/** The 100 newest recognitions, with your totals and this month's most recognised. */
export async function fetchRecognitions(): Promise<RecognitionData> {
  const { data } = await apiClient.get<RecognitionsApi>("/api/recognitions/", {
    params: { page_size: PAGE_SIZE },
  });
  return {
    asOf: data.asOf,
    recognitions: data.recognitions.map((row) => ({
      ...row,
      recipient: { ...row.recipient, tone: toneFor(row.recipient.id) },
    })),
    you: data.you,
    mostRecognised: data.mostRecognised.map(
      (person): RecognitionLeader => ({ ...person, tone: toneFor(person.id) })
    ),
    nominationReward: data.nominationReward,
  };
}

export async function submitNomination(payload: NominationPayload): Promise<NominationResult> {
  const { data } = await apiClient.post<NominationResult>("/api/recognitions/", payload);
  return data;
}
