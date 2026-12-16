// Mock data for /leaderboard/flo-cash, matching the Figma frame.
// TODO(api): replace with the wallet, transactions and merch endpoints once they exist.
import type { FloCashData } from "../types";

export const FLO_CASH_DATA: FloCashData = {
  balance: 1240,
  earnedThisTerm: 1980,
  // Newest first.
  transactions: [
    { id: "t-1211", date: "2026-12-11", description: "Engagement points, 320 this week", amount: 320 },
    { id: "t-1209", date: "2026-12-09", description: "Achievement: Early Bird", amount: 75 },
    { id: "t-1204", date: "2026-12-04", description: "Challenge bonus: Meeting Streak", amount: 150 },
    { id: "t-1130", date: "2026-11-30", description: "Redeemed: FloBrain Mousepad", amount: -180 },
    { id: "t-1127", date: "2026-11-27", description: "Engagement points, 290 this week", amount: 290 },
    { id: "t-1120", date: "2026-11-20", description: "Peer nomination submitted", amount: 50 },
    { id: "t-1114", date: "2026-11-14", description: "Redeemed: FloLabs Coffee Mug", amount: -260 },
    { id: "t-1113", date: "2026-11-13", description: "Engagement points, 340 this week", amount: 340 },
    { id: "t-1107", date: "2026-11-07", description: "Challenge bonus: Onboarding Week", amount: 100 },
    { id: "t-1106", date: "2026-11-06", description: "Engagement points, 280 this week", amount: 280 },
    { id: "t-1103", date: "2026-11-03", description: "Achievement: First Commit", amount: 50 },
    { id: "t-1030", date: "2026-10-30", description: "Engagement points, 345 this week", amount: 345 },
  ],
  merch: [
    { id: "m-hoodie", name: "FloLabs Hoodie", category: "apparel", price: 800 },
    { id: "m-crewneck", name: "UX Team Crewneck", category: "apparel", price: 700 },
    { id: "m-tank", name: "MoodChanger Tank", category: "apparel", price: 480 },
    { id: "m-tee", name: "Robotics Tee", category: "apparel", price: 450 },
    { id: "m-mug", name: "FloLabs Coffee Mug", category: "desk", price: 260 },
    { id: "m-mousepad", name: "FloBrain Mousepad", category: "desk", price: 180 },
  ],
};
