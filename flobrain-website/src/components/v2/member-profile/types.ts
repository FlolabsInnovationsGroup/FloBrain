export type AvailabilityStatus = "online" | "away" | "leave" | "hidden";
export type MembershipStatus = "active" | "inactive";
export type TeamTone = "blue" | "purple";
export type InactiveReason = "Graduated" | "Offboarding" | "Terminated";

export type TeamAssignment = {
  id: string;
  name: string;
  tone: TeamTone;
  teamLead: string;
  product: string;
  isPrimary?: boolean;
};

export type LeavePeriod = {
  /** ISO date, e.g. "2026-12-29". */
  from: string;
  /** ISO date, e.g. "2027-01-05". */
  until: string;
  note: string;
};

export type DueTask = {
  id: string;
  title: string;
  /** Short due label, e.g. "Dec 31". */
  dueLabel: string;
};

export type LeaveFormValues = {
  from: string;
  until: string;
  note: string;
};

export type LeaveFormErrors = Partial<Record<"from" | "until", string>>;

/**
 * Shape returned by a future member-profile endpoint. The current UI reads it
 * from static mock data so the components can later become API-driven without
 * changing their props.
 */
export type MemberProfile = {
  id: string;
  slug: string;
  initials: string;
  fullName: string;
  displayName: string;
  email: string;
  phone: string;
  /** Pre-formatted local time label, e.g. "GMT+1 · 11:52 AM local". */
  timeZone: string;
  bio: string;
  role: string;
  employmentType: string;
  /** Pre-formatted join date, e.g. "Sep 8, 2026". */
  joinedOn: string;
  accessLevel: string;
  availability: AvailabilityStatus;
  membership: MembershipStatus;
  teams: TeamAssignment[];
  /** Used when membership is inactive. */
  inactiveSince: string;
  inactiveReason: string;
  leave: LeavePeriod | null;
  dueWhileAway: DueTask[];
};

export type ProfileFormValues = {
  displayName: string;
  phone: string;
  bio: string;
};

export type ProfileFormErrors = Partial<Record<keyof ProfileFormValues, string>>;

export type ToastMessage = {
  title: string;
  description: string;
};
