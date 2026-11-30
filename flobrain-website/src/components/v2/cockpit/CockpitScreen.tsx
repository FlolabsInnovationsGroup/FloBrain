"use client";

import { useQuery } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { fetchProfileName, v2Keys } from "@/lib/v2-api";
import { ChatHeader } from "../chats/ChatHeader";
import {
  CurrentTasksCard,
  HoursCard,
  ModuleLinks,
  TeamCard,
  WeeklyTasksCard,
} from "./CockpitCards";
import {
  type CockpitState,
  greetingFor,
  internshipWeek,
  mockCockpitData,
  weekdayDate,
} from "./cockpitData";
import "../chats/ChatViews.css";
import "./Cockpit.css";

/**
 * Member Cockpit (frames C10 default, C11 new member, C12 loading).
 * Only the member's name is live; the blocks use mock data until a Cockpit API exists.
 */
export function CockpitScreen({ state = "default", now }: { state?: CockpitState; now?: Date }) {
  const today = now ?? new Date();
  const data = mockCockpitData(state, today);
  const { isAuthenticated } = useAuth();
  const { data: profile } = useQuery({
    queryKey: v2Keys.profile,
    queryFn: fetchProfileName,
    enabled: isAuthenticated,
  });
  const firstName = profile?.fullName?.trim().split(/\s+/)[0];
  const week = internshipWeek(data.startedOn, today);
  const dateLabel = weekdayDate(today);

  const greeting =
    state === "empty"
      ? `Welcome to FloBrain${firstName ? `, ${firstName}` : ""}`
      : `${greetingFor(today)}${firstName ? `, ${firstName}` : ""}`;

  return (
    <div className="fb-v2-chat fb-v2-cockpit">
      <ChatHeader
        title="Cockpit"
        subtitle={
          state === "loading"
            ? "Your internship at a glance · Updating…"
            : "Your internship at a glance · Updated just now"
        }
        workspace={
          <>
            <Lock size={12} strokeWidth={2} aria-hidden="true" />
            Only visible to you
          </>
        }
      />
      <div className="fb-v2-cockpit-body">
        <div className="fb-v2-cockpit-greeting">
          <h2 className="fb-v2-cockpit-hello">{greeting}</h2>
          <p className="fb-v2-cockpit-card-sub">
            {state === "empty"
              ? "Week 1 of your internship"
              : `Week ${week} of your internship · ${dateLabel}`}
          </p>
        </div>
        <div className="fb-v2-cockpit-row fb-v2-cockpit-row-stats">
          <HoursCard state={state} data={data} />
          <WeeklyTasksCard state={state} data={data} now={today} />
        </div>
        <div className="fb-v2-cockpit-row fb-v2-cockpit-row-lists">
          <CurrentTasksCard state={state} data={data} now={today} />
          <TeamCard state={state} data={data} />
        </div>
        <ModuleLinks />
      </div>
    </div>
  );
}
