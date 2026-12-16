import type { ReactNode } from "react";
import { TimerShell } from "./components/TimerShell";

export default function TimeLayout({ children }: { children: ReactNode }) {
  return <TimerShell>{children}</TimerShell>;
}
