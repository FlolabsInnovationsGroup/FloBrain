// View models for the Leaderboard Challenges, Flo-Cash and Recognition pages.
// Screens take these as props, so the mock data can later be swapped for API responses.
import type { AvatarTone } from "./mockData";

/* ─── Challenges ─── */

export type ChallengeStatus = "active" | "completed" | "upcoming" | "missed";

export interface Challenge {
  id: string;
  title: string;
  /** Short goal, e.g. "Complete 5 research summaries". */
  description: string;
  bonusPoints: number;
  status: ChallengeStatus;
  /** Progress so far and the goal, e.g. 3 of 5. */
  current: number;
  target: number;
  /** ISO date (YYYY-MM-DD). Last day of an active challenge. */
  endsOn?: string;
  /** ISO date. When a completed challenge was finished. */
  completedOn?: string;
  /** ISO date. When an upcoming challenge opens. */
  startsOn?: string;
  /** How progress is counted, shown under the deadline. */
  note?: string;
}

export interface ChallengesData {
  /** ISO date the "days left" counts are measured from. */
  asOf: string;
  challenges: readonly Challenge[];
}

/* ─── Flo-Cash ─── */

export type FloCashTransactionKind = "earned" | "spent";

export interface FloCashTransaction {
  id: string;
  /** ISO date. */
  date: string;
  description: string;
  /** Positive for earnings, negative for spending. */
  amount: number;
}

export interface MerchItem {
  id: string;
  name: string;
  /** Lower case; "apparel" and "desk" have their own filter. */
  category: string;
  /** Price in FloCash. */
  price: number;
  /** Product photo. Without one, the card shows an image placeholder. */
  imageUrl?: string;
}

export interface FloCashData {
  balance: number;
  earnedThisTerm: number;
  transactions: readonly FloCashTransaction[];
  merch: readonly MerchItem[];
}

/* ─── Recognition ─── */

export type RecognitionCategory = "team-impact" | "guidance" | "availability" | "motivation";

export interface Recognition {
  id: string;
  /** `isYou` marks recognitions about the current user; their card is highlighted. */
  recipient: { name: string; initials: string; tone: AvatarTone; isYou?: boolean };
  /** Short headline, e.g. "Carried the Robotics sprint". */
  title: string;
  message: string;
  nominatedBy: string;
  /** True when the recipient is on the current user's team. */
  sameTeam: boolean;
  category: RecognitionCategory;
  /** ISO date of the nomination; shown relative to `asOf`. */
  date: string;
}

export interface RecognitionLeader {
  id: string;
  name: string;
  initials: string;
  tone: AvatarTone;
  count: number;
}

export interface RecognitionData {
  /** ISO date the relative dates ("2d ago") are measured from. */
  asOf: string;
  /** Newest first. */
  recognitions: readonly Recognition[];
  you: {
    receivedThisTerm: number;
    nominationsSent: number;
    floCashEarned: number;
    nominationsLeftThisWeek: number;
  };
  /** Ranked by count, highest first. */
  mostRecognised: readonly RecognitionLeader[];
  /** FloCash paid for an approved nomination; 0 = no reward. */
  nominationReward: number;
}
