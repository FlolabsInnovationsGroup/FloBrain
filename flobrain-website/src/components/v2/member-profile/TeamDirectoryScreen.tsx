"use client";

import { ChevronDown, ClipboardPlus, MessageCircle } from "lucide-react";
import { useState } from "react";

import { cn } from "@/lib/utils";

import { AssignLeaveWarning } from "./AssignLeaveWarning";
import { MakeInactiveDialog } from "./MakeInactiveDialog";
import { directoryLeaveLabel, membershipSaveError } from "./mockData";
import {
  BasicInformationCard,
  InfoBanner,
  LockHint,
  ProfileBreadcrumb,
  ProfileHeader,
  RoleAndTeamsCard,
  SectionHeading,
} from "./primitives";
import type { InactiveReason, MemberProfile, MembershipStatus } from "./types";

import "./member-profile.css";

export function TeamDirectoryScreen({
  member,
  initialMembership = "active",
  initialAssignWarning = false,
  initialInactiveDialog = false,
  initialInactiveFailed = false,
}: {
  member: MemberProfile;
  initialMembership?: MembershipStatus;
  initialAssignWarning?: boolean;
  initialInactiveDialog?: boolean;
  initialInactiveFailed?: boolean;
}) {
  const [membership, setMembership] = useState<MembershipStatus>(initialMembership);
  const [inactiveReason, setInactiveReason] = useState(member.inactiveReason);
  const [inactiveDialogOpen, setInactiveDialogOpen] = useState(
    initialInactiveDialog || initialInactiveFailed
  );
  const [inactiveFailed, setInactiveFailed] = useState(initialInactiveFailed);
  const [assignWarningOpen, setAssignWarningOpen] = useState(initialAssignWarning);
  const isInactive = membership === "inactive";
  const isOnLeave = !isInactive && member.availability === "leave" && member.leave;
  const titleId = "mp-directory-profile-name";
  const availabilityLabel =
    isOnLeave && member.leave ? directoryLeaveLabel(member.leave) : undefined;

  function handleMembershipChange(next: MembershipStatus) {
    if (next === "inactive" && membership === "active") {
      setInactiveDialogOpen(true);
      return;
    }
    setMembership(next);
    setInactiveFailed(false);
  }

  function handleMakeInactive(reason: InactiveReason) {
    if (!inactiveFailed) {
      setInactiveFailed(true);
      return;
    }
    setInactiveReason(reason);
    setMembership("inactive");
    setInactiveDialogOpen(false);
    setInactiveFailed(false);
  }

  function handleAssignTask() {
    if (isOnLeave) {
      setAssignWarningOpen(true);
      return;
    }
  }

  return (
    <main className="fb-v2-member-profile" aria-labelledby={titleId}>
      <ProfileBreadcrumb
        items={[
          { label: "Lead Controls", href: "/leadership/dashboard" },
          { label: "Team Directory" },
          { label: member.fullName },
        ]}
      />

      {isInactive ? (
        <InfoBanner>
          <strong>
            {member.displayName} is inactive since {member.inactiveSince} ({inactiveReason}).
          </strong>{" "}
          You can&apos;t assign new tasks or start new one-on-one messages. Their past tasks and
          messages stay available to read.
        </InfoBanner>
      ) : null}

      <ProfileHeader
        profile={member}
        availability={isInactive ? "hidden" : member.availability}
        availabilityLabel={availabilityLabel}
        membership={membership}
        membershipLabel={isInactive ? `Inactive · ${inactiveReason}` : "Active member"}
        titleId={titleId}
        avatarMuted={isInactive}
        availabilityHelper={
          isInactive
            ? "Hidden while membership is inactive"
            : isOnLeave
              ? `Set by ${member.displayName}`
              : undefined
        }
        actions={
          <div className="mp-assign-wrap">
            <button type="button" className="mp-btn mp-btn-ghost" disabled={isInactive}>
              <MessageCircle size={14} aria-hidden="true" />
              Message
            </button>
            <button
              type="button"
              className="mp-btn mp-btn-primary"
              disabled={isInactive}
              onClick={handleAssignTask}
            >
              <ClipboardPlus size={14} aria-hidden="true" />
              Assign task
            </button>
            {assignWarningOpen && member.leave ? (
              <AssignLeaveWarning
                displayName={member.displayName}
                leave={member.leave}
                onCancel={() => setAssignWarningOpen(false)}
                onConfirm={() => setAssignWarningOpen(false)}
              />
            ) : null}
          </div>
        }
        actionsHelper={isInactive ? "Not available for inactive members" : undefined}
      >
        <div className="mp-meta-item">
          <label className="mp-meta-label" htmlFor="mp-membership-select">
            Change membership
          </label>
          <div className="mp-select-wrap" data-status={membership}>
            <span className="mp-select-dot" aria-hidden="true" />
            <select
              id="mp-membership-select"
              className="mp-select"
              value={membership}
              onChange={(event) => handleMembershipChange(event.target.value as MembershipStatus)}
            >
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
            <ChevronDown size={13} aria-hidden="true" className="mp-select-chevron" />
          </div>
          <span className="mp-meta-helper">Team leads and admins only</span>
        </div>
      </ProfileHeader>

      <div className={cn("mp-grid", isInactive && "mp-grid-directory")}>
        <section className="mp-section" aria-labelledby="mp-basic-heading">
          <SectionHeading id="mp-basic-heading">Basic information</SectionHeading>
          <BasicInformationCard profile={member} />
        </section>

        <section className="mp-section" aria-labelledby="mp-role-heading">
          <SectionHeading id="mp-role-heading">Role and teams</SectionHeading>
          <RoleAndTeamsCard profile={member} />
          <LockHint className="mp-section-footnote">
            Role and teams are set by a team lead or an admin.
          </LockHint>
        </section>
      </div>

      {inactiveDialogOpen ? (
        <MakeInactiveDialog
          fullName={member.fullName}
          displayName={member.displayName}
          errorMessage={inactiveFailed ? membershipSaveError(member.displayName) : null}
          onCancel={() => {
            setInactiveDialogOpen(false);
            setInactiveFailed(false);
          }}
          onConfirm={handleMakeInactive}
        />
      ) : null}
    </main>
  );
}
