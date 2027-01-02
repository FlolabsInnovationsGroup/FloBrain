import type {
  AvailabilityStatus,
  DueTask,
  InactiveReason,
  LeaveFormErrors,
  LeaveFormValues,
  LeavePeriod,
  MemberProfile,
  ProfileFormErrors,
  ProfileFormValues,
  ToastMessage,
} from "./types";

export const PROFILE_BIO_MAX_LENGTH = 280;
export const PROFILE_PHOTO_MAX_BYTES = 5 * 1024 * 1024;

export const INACTIVE_REASONS: ReadonlyArray<{
  value: InactiveReason;
  description: string;
}> = [
  { value: "Graduated", description: "Finished the internship" },
  { value: "Offboarding", description: "Leaving, handover in progress" },
  { value: "Terminated", description: "Membership ended" },
];

export const AVAILABILITY_OPTIONS: ReadonlyArray<{
  value: Exclude<AvailabilityStatus, "hidden">;
  label: string;
  description: string;
}> = [
  {
    value: "online",
    label: "Online",
    description: "Around and available for work and messages.",
  },
  {
    value: "away",
    label: "Away",
    description: "Stepped out for a while. Your team can still assign work.",
  },
  {
    value: "leave",
    label: "Leave",
    description: "Off for a set period. You'll pick the dates next.",
  },
];

const SHARED_TEAMS = [
  {
    id: "product-design",
    name: "Product Design",
    tone: "blue",
    teamLead: "Jordan Reyes",
    product: "FloBrain Portal",
    isPrimary: true,
  },
  {
    id: "ux-research",
    name: "UX Research",
    tone: "purple",
    teamLead: "Sam Patel",
    product: "FloHealth Buddy",
  },
] as const;

export const DEFAULT_LEAVE: LeavePeriod = {
  from: "2026-12-29",
  until: "2027-01-05",
  note: "Holiday break. Back on Jan 5.",
};

export const DEFAULT_LEAVE_FORM: LeaveFormValues = {
  from: "Dec 29, 2026",
  until: "Jan 5, 2027",
  note: DEFAULT_LEAVE.note,
};

export const DUE_WHILE_AWAY: DueTask[] = [
  { id: "weekly-report", title: "Weekly report", dueLabel: "Dec 31" },
  { id: "brand-review", title: "Brand review", dueLabel: "Jan 2" },
];

const SHARED_PROFILE_FIELDS = {
  id: "member-alex-morgan",
  slug: "alex-morgan",
  initials: "AM",
  fullName: "Alex Morgan",
  displayName: "Alex",
  email: "alex.morgan@example.com",
  phone: "+1 555 010 2030",
  timeZone: "GMT+1 · 11:52 AM local",
  bio: "Product designer on FloBrain Portal. Focused on onboarding and profile flows. Ask me about Figma components.",
  role: "Product Designer",
  employmentType: "Intern",
  joinedOn: "Sep 8, 2026",
  accessLevel: "Member",
  teams: [...SHARED_TEAMS],
  inactiveSince: "Dec 1, 2026",
  inactiveReason: "Graduated",
  leave: null,
  dueWhileAway: [...DUE_WHILE_AWAY],
};

/** Signed-in member viewing their own profile (/my-profile). */
export const MY_PROFILE_DATA: MemberProfile = {
  ...SHARED_PROFILE_FIELDS,
  availability: "online",
  membership: "active",
};

export const LEAVE_PROFILE_DATA: MemberProfile = {
  ...MY_PROFILE_DATA,
  availability: "leave",
  leave: { ...DEFAULT_LEAVE },
};

/** Member viewed by a lead from the Team Directory (/team-directory/[memberId]). */
export const TEAM_DIRECTORY_MEMBERS: Readonly<Record<string, MemberProfile>> = {
  [MY_PROFILE_DATA.slug]: {
    ...SHARED_PROFILE_FIELDS,
    availability: "away",
    membership: "active",
  },
  "alex-morgan-leave": {
    ...SHARED_PROFILE_FIELDS,
    id: "member-alex-morgan-leave",
    slug: "alex-morgan-leave",
    availability: "leave",
    membership: "active",
    leave: { ...DEFAULT_LEAVE },
  },
  "empty-member": {
    ...SHARED_PROFILE_FIELDS,
    id: "member-empty",
    slug: "empty-member",
    initials: "EM",
    fullName: "Empty Member",
    displayName: "Empty",
    email: "empty.member@example.com",
    phone: "",
    bio: "",
    teams: [],
    availability: "online",
    membership: "active",
    leave: null,
    dueWhileAway: [],
  },
  "long-name": {
    ...SHARED_PROFILE_FIELDS,
    id: "member-long-name",
    slug: "long-name",
    initials: "AM",
    fullName: "Alexandria Morgan-Whitfield the Third of Product Design",
    displayName: "Alexandria",
    email: "alexandria.morgan.whitfield@example.com",
    availability: "online",
    membership: "active",
  },
};

export function getTeamDirectoryMember(memberId: string): MemberProfile | undefined {
  return TEAM_DIRECTORY_MEMBERS[memberId];
}

export function getMyProfileMock(variant?: string): MemberProfile {
  if (variant === "empty") return TEAM_DIRECTORY_MEMBERS["empty-member"];
  if (variant === "long") return TEAM_DIRECTORY_MEMBERS["long-name"];
  if (variant === "leave") return LEAVE_PROFILE_DATA;
  return MY_PROFILE_DATA;
}

export const PROFILE_UPDATED_TOAST: ToastMessage = {
  title: "Profile updated",
  description: "Your team now sees your new details.",
};

export const PROFILE_SAVE_ERROR_MESSAGE =
  "We couldn't save your profile. Your edits are still here. Check your connection and try again.";

export const AVAILABILITY_SAVE_ERROR: ToastMessage = {
  title: "Couldn't update your availability",
  description: "You still show as Online. Try again.",
};

export const MEMBERSHIP_SAVE_ERROR =
  "Couldn't change Alex's membership. Nothing changed. Try again.";

export const LEAVE_DATE_ERROR = "Pick an end date after the start date.";

export function availabilitySaveError(currentLabel: string): ToastMessage {
  return {
    title: AVAILABILITY_SAVE_ERROR.title,
    description: `You still show as ${currentLabel}. Try again.`,
  };
}

export function leaveSavedToast(leave: LeavePeriod): ToastMessage {
  return {
    title: `You're on leave from ${formatMonthDay(leave.from)} to ${formatMonthDay(leave.until)}`,
    description: "Your team leads can see this.",
  };
}

export function membershipSaveError(displayName: string): string {
  return `Couldn't change ${displayName}'s membership. Nothing changed. Try again.`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function parseProfileDate(value: string): Date | null {
  const trimmed = value.trim();
  if (!trimmed) return null;

  const iso = /^(\d{4})-(\d{2})-(\d{2})$/.exec(trimmed);
  if (iso) {
    const date = new Date(Date.UTC(Number(iso[1]), Number(iso[2]) - 1, Number(iso[3])));
    return Number.isNaN(date.getTime()) ? null : date;
  }

  const named = /^([A-Za-z]{3})\s+(\d{1,2}),\s+(\d{4})$/.exec(trimmed);
  if (!named) return null;
  const month = MONTHS.findIndex((item) => item.toLowerCase() === named[1].toLowerCase());
  if (month < 0) return null;
  const date = new Date(Date.UTC(Number(named[3]), month, Number(named[2])));
  return Number.isNaN(date.getTime()) ? null : date;
}

export function toIsoDate(date: Date): string {
  const year = date.getUTCFullYear();
  const month = String(date.getUTCMonth() + 1).padStart(2, "0");
  const day = String(date.getUTCDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function formatProfileDate(iso: string): string {
  const date = parseProfileDate(iso);
  if (!date) return iso;
  return `${MONTHS[date.getUTCMonth()]} ${date.getUTCDate()}, ${date.getUTCFullYear()}`;
}

export function formatMonthDay(iso: string): string {
  const date = parseProfileDate(iso);
  if (!date) return iso;
  return `${MONTHS[date.getUTCMonth()]} ${date.getUTCDate()}`;
}

export function ownLeaveLabel(leave: LeavePeriod): string {
  return `On leave · until ${formatMonthDay(leave.until)}`;
}

export function directoryLeaveLabel(leave: LeavePeriod): string {
  return `On leave · ${formatMonthDay(leave.from)} to ${formatMonthDay(leave.until)}`;
}

export function getLeaveFormValues(leave: LeavePeriod | null): LeaveFormValues {
  if (!leave) return { ...DEFAULT_LEAVE_FORM };
  return {
    from: formatProfileDate(leave.from),
    until: formatProfileDate(leave.until),
    note: leave.note,
  };
}

export function validateLeaveForm(values: LeaveFormValues): LeaveFormErrors {
  const errors: LeaveFormErrors = {};
  const from = parseProfileDate(values.from);
  const until = parseProfileDate(values.until);

  if (!from) errors.from = "Enter a start date, like Dec 29, 2026.";
  if (!until) errors.until = "Enter an end date, like Jan 5, 2027.";
  if (from && until && until.getTime() <= from.getTime()) {
    errors.until = LEAVE_DATE_ERROR;
  }

  return errors;
}

export function leaveFromForm(values: LeaveFormValues): LeavePeriod | null {
  const from = parseProfileDate(values.from);
  const until = parseProfileDate(values.until);
  if (!from || !until) return null;
  return {
    from: toIsoDate(from),
    until: toIsoDate(until),
    note: values.note.trim(),
  };
}

export function getProfileFormValues(profile: MemberProfile): ProfileFormValues {
  return {
    displayName: profile.displayName,
    phone: profile.phone,
    bio: profile.bio,
  };
}

export function validateProfileForm(values: ProfileFormValues): ProfileFormErrors {
  const errors: ProfileFormErrors = {};
  const displayName = values.displayName.trim();

  if (!displayName) {
    errors.displayName = "Display name can't be empty.";
  }

  const phone = values.phone.trim();
  const phoneDigits = phone.replace(/\D/g, "");
  if (!phone.startsWith("+") || phoneDigits.length < 10) {
    errors.phone = "Enter a full phone number with country code, like +1 555 010 2030.";
  }

  if (values.bio.length > PROFILE_BIO_MAX_LENGTH) {
    errors.bio = `Bio can't be longer than ${PROFILE_BIO_MAX_LENGTH} characters.`;
  }

  return errors;
}
