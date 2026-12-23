// Display formatting for the Leaderboard views. Dates are ISO (YYYY-MM-DD) and
// treated as calendar days, so time zones never shift them.

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const numberFormatter = new Intl.NumberFormat("en-US");

function parts(iso: string): { year: number; month: number; day: number } {
  const [year, month, day] = iso.split("-").map(Number);
  return { year, month: month - 1, day };
}

function toUTC(iso: string): number {
  const { year, month, day } = parts(iso);
  return Date.UTC(year, month, day);
}

/** "Dec." — May has no dot because it is not abbreviated. */
function monthLabel(month: number): string {
  const name = MONTHS[month];
  return name === "May" ? name : `${name}.`;
}

/** "Dec. 18" */
export function formatShortDate(iso: string): string {
  const { month, day } = parts(iso);
  return `${monthLabel(month)} ${day}`;
}

/** "Fri, Dec. 18" */
export function formatWeekdayDate(iso: string): string {
  const weekday = WEEKDAYS[new Date(toUTC(iso)).getUTCDay()];
  return `${weekday}, ${formatShortDate(iso)}`;
}

/** "Jan. 2027" */
export function formatMonthYear(iso: string): string {
  const { year, month } = parts(iso);
  return `${monthLabel(month)} ${year}`;
}

/** Whole days from `from` to `to`; negative when `to` is earlier. */
export function daysBetween(from: string, to: string): number {
  return Math.round((toUTC(to) - toUTC(from)) / 86_400_000);
}

/** "2 days left", "1 day left", "Ends today" */
export function formatDaysLeft(days: number): string {
  if (days <= 0) return "Ends today";
  return `${days} ${days === 1 ? "day" : "days"} left`;
}

/** "2d ago", "1w ago", "today" */
export function formatDaysAgo(days: number): string {
  if (days <= 0) return "today";
  if (days < 7) return `${days}d ago`;
  return `${Math.floor(days / 7)}w ago`;
}

export function formatNumber(value: number): string {
  return numberFormatter.format(value);
}

/** "+150" / "-180" (true minus sign is avoided so screen readers say "minus"). */
export function formatSigned(value: number): string {
  return `${value < 0 ? "-" : "+"}${formatNumber(Math.abs(value))}`;
}

/** FloCash amounts: "ƒ1,980", "+ƒ320", "-ƒ180". */
export function formatFloCash(value: number, { signed = false } = {}): string {
  const amount = `ƒ${formatNumber(Math.abs(value))}`;
  if (!signed) return value < 0 ? `-${amount}` : amount;
  return `${value < 0 ? "-" : "+"}${amount}`;
}

export function percentOf(current: number, target: number): number {
  if (target <= 0) return 0;
  return Math.round((Math.min(current, target) / target) * 100);
}
