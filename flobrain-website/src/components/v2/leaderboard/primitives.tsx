// Small building blocks shared by the Leaderboard views (Overview, Challenges,
// Flo-Cash, Recognition). Styles: .lb-* in leaderboard.css, .fb-v2-lb-* in globals.css.
import { cn } from "@/lib/utils";

type ProgressBarProps = {
  percent: number;
  label: string;
  valueText?: string;
  variant?: "default" | "thin-accent";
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
  /** Shown after the label, e.g. "Active 3". */
  count?: number;
};

/** Row of pill toggles. The selected pill is filled blue; it filters content on the page. */
export function FilterPills<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  /** Accessible name for the group, e.g. "Filter challenges". */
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
