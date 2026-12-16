import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Time",
};

/**
 * Default Timer page (Figma "new time picker empty"): the shared Timer chrome from
 * layout.tsx with a blank content area. Nothing is selected until the user picks
 * Weekly, Monthly or a tab, or starts a timer.
 */
export default function MyTimePage() {
  return null;
}
