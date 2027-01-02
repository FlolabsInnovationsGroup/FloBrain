import { AlertTriangle, CheckCircle2, Info, Lock, type LucideIcon } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import type { AvailabilityStatus, MemberProfile, MembershipStatus, ToastMessage } from "./types";

export type BreadcrumbItem = {
  label: string;
  href?: string;
};

export function ProfileBreadcrumb({ items }: { items: readonly BreadcrumbItem[] }) {
  return (
    <nav className="mp-breadcrumb" aria-label="Breadcrumb">
      <ol>
        {items.map((item, index) => {
          const isLast = index === items.length - 1;
          return (
            <li key={`${item.label}-${index}`}>
              {item.href && !isLast ? (
                <Link href={item.href} className="mp-breadcrumb-link">
                  {item.label}
                </Link>
              ) : (
                <span
                  className={cn("mp-breadcrumb-item", isLast && "mp-breadcrumb-current")}
                  aria-current={isLast ? "page" : undefined}
                >
                  {item.label}
                </span>
              )}
              {!isLast ? (
                <span className="mp-breadcrumb-sep" aria-hidden="true">
                  /
                </span>
              ) : null}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export const AVAILABILITY_META: Record<
  AvailabilityStatus,
  { label: string; tone: "green" | "orange" | "purple" | "neutral"; showDot: boolean }
> = {
  online: { label: "Online", tone: "green", showDot: true },
  away: { label: "Away", tone: "orange", showDot: true },
  leave: { label: "Leave", tone: "purple", showDot: true },
  hidden: { label: "Not shown", tone: "neutral", showDot: false },
};

export function StatusPill({
  tone,
  showDot = false,
  children,
}: {
  tone: "green" | "orange" | "purple" | "neutral";
  showDot?: boolean;
  children: ReactNode;
}) {
  return (
    <span className={cn("mp-pill", `mp-pill-${tone}`)}>
      {showDot ? <span className="mp-pill-dot" aria-hidden="true" /> : null}
      {children}
    </span>
  );
}

export function ProfileAvatar({
  initials,
  src,
  alt,
  muted = false,
  availability,
  size = "lg",
}: {
  initials: string;
  src?: string | null;
  alt?: string;
  muted?: boolean;
  availability?: AvailabilityStatus;
  size?: "lg" | "sm";
}) {
  const showDot = !muted && availability && availability !== "hidden";

  return (
    <span
      className={cn(
        "mp-avatar",
        size === "lg" ? "mp-avatar-lg" : "mp-avatar-sm",
        muted && "mp-avatar-muted"
      )}
      data-availability={availability}
    >
      {src ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={src} alt={alt ?? "Profile photo"} className="mp-avatar-image" />
      ) : (
        <span aria-hidden="true">{initials}</span>
      )}
      {showDot ? <span className="mp-avatar-dot" aria-hidden="true" /> : null}
    </span>
  );
}

export function LockHint({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span className={cn("mp-lock-hint", className)}>
      <Lock size={10} strokeWidth={2.4} aria-hidden="true" />
      <span>{children}</span>
    </span>
  );
}

export function SectionHeading({ id, children }: { id: string; children: ReactNode }) {
  return (
    <h2 id={id} className="mp-section-heading">
      {children}
    </h2>
  );
}

export type ProfileHeaderProps = {
  profile: MemberProfile;
  availability: AvailabilityStatus;
  membership: MembershipStatus;
  membershipLabel: string;
  titleId?: string;
  avatarSrc?: string | null;
  avatarMuted?: boolean;
  availabilityHelper?: ReactNode;
  availabilityControl?: ReactNode;
  availabilityLabel?: string;
  membershipHelper?: ReactNode;
  actions?: ReactNode;
  actionsHelper?: ReactNode;
  children?: ReactNode;
};

export function ProfileHeader({
  profile,
  availability,
  membership,
  membershipLabel,
  titleId = "mp-profile-name",
  avatarSrc,
  avatarMuted = false,
  availabilityHelper,
  availabilityControl,
  availabilityLabel,
  membershipHelper,
  actions,
  actionsHelper,
  children,
}: ProfileHeaderProps) {
  const availabilityMeta = AVAILABILITY_META[availability];
  const membershipTone = membership === "active" ? "green" : "neutral";

  return (
    <header className="mp-header-card">
      <ProfileAvatar
        initials={profile.initials}
        src={avatarSrc}
        alt={avatarSrc ? `${profile.fullName} profile photo` : undefined}
        muted={avatarMuted}
        availability={availability}
      />
      <div className="mp-header-body">
        <h1 id={titleId} className="mp-name">
          {profile.fullName}
        </h1>
        <p className="mp-subtitle">
          {profile.role} · {profile.employmentType} · Joined {profile.joinedOn}
        </p>
        <div className="mp-header-meta">
          <div className="mp-meta-item">
            <span className="mp-meta-label">Availability</span>
            {availabilityControl ?? (
              <StatusPill tone={availabilityMeta.tone} showDot={availabilityMeta.showDot}>
                {availabilityLabel ?? availabilityMeta.label}
              </StatusPill>
            )}
            {availabilityHelper ? (
              <span className="mp-meta-helper">{availabilityHelper}</span>
            ) : null}
          </div>
          <div className="mp-meta-item">
            <span className="mp-meta-label">Membership</span>
            <StatusPill tone={membershipTone}>{membershipLabel}</StatusPill>
            {membershipHelper ? <span className="mp-meta-helper">{membershipHelper}</span> : null}
          </div>
          {children}
        </div>
      </div>
      {actions || actionsHelper ? (
        <div className="mp-header-actions">
          {actions ? <div className="mp-header-buttons">{actions}</div> : null}
          {actionsHelper ? <p className="mp-header-actions-helper">{actionsHelper}</p> : null}
        </div>
      ) : null}
    </header>
  );
}

export function BasicInformationCard({ profile }: { profile: MemberProfile }) {
  const rows: Array<{ label: string; value: ReactNode; wide?: boolean }> = [
    { label: "Full name", value: profile.fullName },
    { label: "Display name", value: profile.displayName },
    { label: "Email", value: profile.email },
    { label: "Phone", value: profile.phone },
    { label: "Time zone", value: profile.timeZone },
    { label: "Bio", value: profile.bio, wide: true },
  ];

  return (
    <dl className="mp-card mp-info-list">
      {rows.map((row) => (
        <div key={row.label} className={cn("mp-info-row", row.wide && "mp-info-row-wide")}>
          <dt>{row.label}</dt>
          <dd>{row.value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function RoleAndTeamsCard({ profile }: { profile: MemberProfile }) {
  return (
    <div className="mp-card mp-role-card">
      <dl className="mp-info-list">
        <div className="mp-info-row">
          <dt>Role</dt>
          <dd>{profile.role}</dd>
        </div>
        <div className="mp-info-row">
          <dt>Access level</dt>
          <dd>{profile.accessLevel}</dd>
        </div>
      </dl>
      <div className="mp-teams-head">
        <span>Assigned teams</span>
        <span className="mp-teams-count">{profile.teams.length}</span>
      </div>
      {profile.teams.length === 0 ? (
        <p className="mp-teams-empty">No teams assigned</p>
      ) : (
        <ul className="mp-teams-list" aria-label="Assigned teams">
          {profile.teams.map((team) => (
            <li key={team.id} className="mp-team-row">
              <span className={cn("mp-team-dot", `mp-team-dot-${team.tone}`)} aria-hidden="true" />
              <span className="mp-team-name">{team.name}</span>
              <span className="mp-team-lead">Team lead: {team.teamLead}</span>
              <span className="mp-team-product">
                {team.product}
                {team.isPrimary ? " · Primary" : ""}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function InfoCallout() {
  return (
    <aside className="mp-callout" aria-label="About availability and membership">
      <Info size={14} aria-hidden="true" className="mp-callout-icon" />
      <p>
        <strong>Availability</strong> shows if you&apos;re around right now (Online, Away, Leave).{" "}
        <strong>Membership</strong> shows if you&apos;re an active member who can get new work. You
        can change your availability. Only your team lead or an admin can change your membership.
      </p>
    </aside>
  );
}

export function InfoBanner({ children }: { children: ReactNode }) {
  return (
    <div className="mp-banner mp-banner-info" role="status">
      <Info size={15} aria-hidden="true" className="mp-banner-icon" />
      <p>{children}</p>
    </div>
  );
}

export function AlertBanner({
  children,
  action,
  icon: Icon = AlertTriangle,
}: {
  children: ReactNode;
  action?: ReactNode;
  icon?: LucideIcon;
}) {
  return (
    <div className="mp-banner mp-banner-alert" role="alert">
      <Icon size={15} aria-hidden="true" className="mp-banner-icon" />
      <p>{children}</p>
      {action ? <div className="mp-banner-action">{action}</div> : null}
    </div>
  );
}

export function ProfileToast({
  toast,
  tone = "success",
}: {
  toast: ToastMessage;
  tone?: "success" | "error";
}) {
  const Icon = tone === "error" ? AlertTriangle : CheckCircle2;
  return (
    <div
      className={tone === "error" ? "mp-toast mp-toast-error" : "mp-toast"}
      role={tone === "error" ? "alert" : "status"}
      aria-live="polite"
    >
      <Icon size={17} aria-hidden="true" className="mp-toast-icon" />
      <div>
        <p className="mp-toast-title">{toast.title}</p>
        <p className="mp-toast-description">{toast.description}</p>
      </div>
    </div>
  );
}
