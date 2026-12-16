import type { Metadata } from "next";
import { TimerMonthlyView } from "../components/TimerMonthlyView";

export const metadata: Metadata = {
  title: "Time – Monthly",
};

export default function MonthlyTimePage() {
  return <TimerMonthlyView />;
}
