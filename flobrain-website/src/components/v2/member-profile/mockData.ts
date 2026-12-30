import type { MemberProfile, ProfileFormErrors, ProfileFormValues, ToastMessage } from "./types";

export const PROFILE_BIO_MAX_LENGTH = 280;
export const PROFILE_PHOTO_MAX_BYTES = 5 * 1024 * 1024;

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
};

/** Signed-in member viewing their own profile (/my-profile). */
export const MY_PROFILE_DATA: MemberProfile = {
  ...SHARED_PROFILE_FIELDS,
  availability: "online",
  membership: "active",
};

/** Member viewed by a lead from the Team Directory (/team-directory/[memberId]). */
export const TEAM_DIRECTORY_MEMBERS: Readonly<Record<string, MemberProfile>> = {
  [MY_PROFILE_DATA.slug]: {
    ...SHARED_PROFILE_FIELDS,
    availability: "away",
    membership: "active",
  },
};

export function getTeamDirectoryMember(memberId: string): MemberProfile | undefined {
  return TEAM_DIRECTORY_MEMBERS[memberId];
}

export const PROFILE_UPDATED_TOAST: ToastMessage = {
  title: "Profile updated",
  description: "Your team now sees your new details.",
};

export const PROFILE_SAVE_ERROR_MESSAGE =
  "We couldn't save your profile. Your edits are still here. Check your connection and try again.";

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
