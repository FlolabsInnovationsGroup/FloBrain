// Shared building blocks for the Leaderboard views.
import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

import type { BadgeRingTone, TextTone } from "./mockData";

const numberFormatter = new Intl.NumberFormat("en-US");

export function formatNumber(value: number): string {
  return numberFormatter.format(value);
}

export function getRankTone(rank: number): "gold" | "silver" | "bronze" | null {
  if (rank === 1) return "gold";
  if (rank === 2) return "silver";
  if (rank === 3) return "bronze";
  return null;
}

export function getBadgeRingClass(tone: BadgeRingTone): string {
  return `lb-ring-${tone}`;
}

export function getTextToneClass(tone: TextTone): string {
  return `lb-text-${tone}`;
}

export function getTrackedStatusLabel(status: "confirmed" | "open" | "flagged"): string {
  if (status === "confirmed") return "Lead confirmed";
  if (status === "flagged") return "Lead flagged a mistake";
  return "Open, waiting on lead";
}

export type ProgressBarProps = {
  percent: number;
  label: string;
  valueText?: string;
  variant?: "default" | "thin-accent" | "accent";
  className?: string;
};

export function ProgressBar({
  percent,
  label,
  valueText,
  variant = "default",
  className,
}: ProgressBarProps) {
  const clamped = Math.max(0, Math.min(100, percent));

  return (
    <span
      className={cn(
        "lb-progress",
        variant === "thin-accent" && "lb-progress-thin-accent",
        variant === "accent" && "lb-progress-accent",
        className
      )}
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(percent)}
      aria-valuetext={valueText ?? `${Math.round(percent)}%`}
    >
      <span className="lb-progress-fill" style={{ width: `${clamped}%` }} />
    </span>
  );
}

export function SectionHead({
  id,
  title,
  meta,
}: {
  id: string;
  title: string;
  meta: string;
}) {
  return (
    <header className="lb-panel-head">
      <h3 id={id} className="lb-section-title">
        {title}
      </h3>
      <span className="lb-section-meta">{meta}</span>
    </header>
  );
}

export function TrackedStatusIcon({ status }: { status: "confirmed" | "open" | "flagged" }) {
  if (status === "confirmed") {
    return (
      <span className="lb-status-icon lb-status-confirmed" aria-hidden="true">
        <Check size={14} strokeWidth={3} />
      </span>
    );
  }

  if (status === "flagged") {
    return (
      <span className="lb-status-icon lb-status-flagged" aria-hidden="true">
        !
      </span>
    );
  }

  return <span className="lb-status-icon lb-status-open" aria-hidden="true" />;
}

export function InitialAvatar({
  initials,
  tone,
  size = 36,
}: {
  initials: string;
  tone: string;
  size?: 22 | 28 | 32 | 36;
}) {
  return (
    <span
      className={cn("lb-avatar", `lb-avatar-${size}`, `lb-tone-${tone}`)}
      aria-hidden="true"
    >
      {initials}
    </span>
  );
}

export type FilterOption<T extends string> = {
  value: T;
  label: string;
  count?: number;
};

export function FilterPills<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly FilterOption<T>[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div className="fb-v2-lb-pills" role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className="fb-v2-lb-pill"
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
        >
          {option.label}
          {option.count === undefined ? null : ` ${option.count}`}
        </button>
      ))}
    </div>
  );
}
