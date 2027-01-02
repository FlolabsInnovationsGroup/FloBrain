"use client";

import { Pencil } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { AvailabilityPicker } from "./AvailabilityPicker";
import { LeaveDatesDialog } from "./LeaveDatesDialog";
import {
  PROFILE_UPDATED_TOAST,
  availabilitySaveError,
  leaveSavedToast,
  ownLeaveLabel,
} from "./mockData";
import {
  BasicInformationCard,
  InfoCallout,
  LockHint,
  ProfileBreadcrumb,
  ProfileHeader,
  ProfileToast,
  RoleAndTeamsCard,
  SectionHeading,
} from "./primitives";
import type {
  AvailabilityStatus,
  LeaveFormErrors,
  LeavePeriod,
  MemberProfile,
  ToastMessage,
} from "./types";

import "./member-profile.css";

type AvailabilityChoice = Exclude<AvailabilityStatus, "hidden">;

export type MemberProfileScreenProps = {
  profile: MemberProfile;
  showUpdatedToast?: boolean;
  initialPickerOpen?: boolean;
  initialLeaveDialog?: boolean;
  initialLeaveErrors?: LeaveFormErrors;
  initialLeaveUntil?: string;
  initialToast?: "leave-saved" | "availability-failed" | null;
};

function currentAvailabilityLabel(
  availability: AvailabilityChoice,
  leave: LeavePeriod | null
): string {
  if (availability === "leave" && leave) return ownLeaveLabel(leave);
  if (availability === "away") return "Away";
  if (availability === "leave") return "Leave";
  return "Online";
}

export function MemberProfileScreen({
  profile,
  showUpdatedToast = false,
  initialPickerOpen = false,
  initialLeaveDialog = false,
  initialLeaveErrors,
  initialLeaveUntil,
  initialToast = null,
}: MemberProfileScreenProps) {
  const router = useRouter();
  const titleId = "mp-profile-name";
  const startingAvailability: AvailabilityChoice =
    profile.availability === "hidden" ? "online" : profile.availability;

  const [availability, setAvailability] = useState<AvailabilityChoice>(startingAvailability);
  const [leave, setLeave] = useState<LeavePeriod | null>(profile.leave);
  const [leaveDialogOpen, setLeaveDialogOpen] = useState(initialLeaveDialog);
  const [saveFailedOnce, setSaveFailedOnce] = useState(initialToast === "availability-failed");
  const [toast, setToast] = useState<ToastMessage | null>(() => {
    if (showUpdatedToast) return PROFILE_UPDATED_TOAST;
    if (initialToast === "leave-saved" && profile.leave) return leaveSavedToast(profile.leave);
    if (initialToast === "availability-failed") {
      return availabilitySaveError(currentAvailabilityLabel(startingAvailability, profile.leave));
    }
    return null;
  });
  const [toastTone, setToastTone] = useState<"success" | "error">(
    initialToast === "availability-failed" ? "error" : "success"
  );

  const label = currentAvailabilityLabel(availability, leave);

  function showSuccess(nextToast: ToastMessage) {
    setToast(nextToast);
    setToastTone("success");
  }

  function applyAvailability(next: AvailabilityChoice, nextLeave: LeavePeriod | null) {
    if (!saveFailedOnce) {
      setSaveFailedOnce(true);
      setToast(availabilitySaveError(label));
      setToastTone("error");
      return;
    }

    setAvailability(next);
    setLeave(nextLeave);
    if (next === "leave" && nextLeave) {
      showSuccess(leaveSavedToast(nextLeave));
      return;
    }
    showSuccess({
      title: `You're ${next === "away" ? "Away" : "Online"}`,
      description: "Your team can see your new availability.",
    });
  }

  function handleAvailabilitySelect(next: AvailabilityChoice) {
    if (next === "leave") {
      setLeaveDialogOpen(true);
      return;
    }
    applyAvailability(next, null);
  }

  function handleLeaveSave(nextLeave: LeavePeriod) {
    setLeaveDialogOpen(false);
    applyAvailability("leave", nextLeave);
  }

  return (
    <main className="fb-v2-member-profile" aria-labelledby={titleId}>
      <ProfileBreadcrumb
        items={[{ label: "Settings", href: "/settings" }, { label: "My profile" }]}
      />

      <ProfileHeader
        profile={profile}
        availability={availability}
        membership={profile.membership}
        membershipLabel={profile.membership === "active" ? "Active member" : "Inactive member"}
        titleId={titleId}
        availabilityHelper="You can change this"
        membershipHelper={<LockHint>Set by your team lead or an admin</LockHint>}
        availabilityControl={
          <AvailabilityPicker
            availability={availability}
            label={label}
            defaultOpen={initialPickerOpen}
            onSelect={handleAvailabilitySelect}
          />
        }
        actions={
          <button
            type="button"
            className="mp-btn mp-btn-primary"
            onClick={() => router.push("/my-profile/edit")}
          >
            <Pencil size={13} aria-hidden="true" />
            Edit profile
          </button>
        }
      />

      <div className="mp-grid">
        <section className="mp-section" aria-labelledby="mp-basic-heading">
          <SectionHeading id="mp-basic-heading">Basic information</SectionHeading>
          <BasicInformationCard profile={profile} />
        </section>

        <section className="mp-section" aria-labelledby="mp-role-heading">
          <SectionHeading id="mp-role-heading">Role and teams</SectionHeading>
          <RoleAndTeamsCard profile={profile} />
          <LockHint className="mp-section-footnote">
            Role and teams are set by a team lead or an admin.
          </LockHint>
        </section>
      </div>

      <InfoCallout />

      {toast ? <ProfileToast toast={toast} tone={toastTone} /> : null}

      {leaveDialogOpen ? (
        <LeaveDatesDialog
          leave={leave}
          dueWhileAway={profile.dueWhileAway}
          initialValues={
            initialLeaveUntil
              ? {
                  from: "Dec 29, 2026",
                  until: initialLeaveUntil,
                  note: leave?.note || "Holiday break. Back on Jan 5.",
                }
              : undefined
          }
          initialErrors={initialLeaveErrors}
          onCancel={() => setLeaveDialogOpen(false)}
          onSave={handleLeaveSave}
        />
      ) : null}
    </main>
  );
}
