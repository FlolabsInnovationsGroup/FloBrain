import type { Metadata } from "next";
import { TimerProjectsView } from "../components/TimerProjectsView";

export const metadata: Metadata = {
  title: "Time – Projects",
};

export default function Page() {
  return <TimerProjectsView />;
}
