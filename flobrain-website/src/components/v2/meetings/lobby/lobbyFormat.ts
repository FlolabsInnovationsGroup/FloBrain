// Formatting for the meeting screens. API times carry a UTC offset and are shown in the
// viewer's own time zone. Values without one ("2026-12-04T11:00" or "2026-12-04") are
// wall-clock times, parsed by hand so time zones never shift them.

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

type Parts = { year: number; month: number; day: number; hour: number; minute: number };

function parse(iso: string): Parts {
  if (iso.includes("T") && hasZone(iso)) {
    const local = new Date(iso);
    return {
      year: local.getFullYear(),
      month: local.getMonth(),
      day: local.getDate(),
      hour: local.getHours(),
      minute: local.getMinutes(),
    };
  }
  const [date, time = "00:00"] = iso.split("T");
  const [year, month, day] = date.split("-").map(Number);
  const [hour, minute] = time.split(":").map(Number);
  return { year, month: month - 1, day, hour, minute };
}

function weekday({ year, month, day }: Parts): string {
  return WEEKDAYS[new Date(Date.UTC(year, month, day)).getUTCDay()];
}

/** "11:00 AM" */
export function formatTime(iso: string): string {
  const { hour, minute } = parse(iso);
  const suffix = hour < 12 ? "AM" : "PM";
  const hour12 = hour % 12 === 0 ? 12 : hour % 12;
  return `${hour12}:${String(minute).padStart(2, "0")} ${suffix}`;
}

/** "Fri, Dec 4, 2026" */
export function formatLongDate(iso: string): string {
  const parts = parse(iso);
  return `${weekday(parts)}, ${MONTHS[parts.month]} ${parts.day}, ${parts.year}`;
}

/** "Thu, Dec 3" */
export function formatShortDate(iso: string): string {
  const parts = parse(iso);
  return `${weekday(parts)}, ${MONTHS[parts.month]} ${parts.day}`;
}

function hasZone(iso: string): boolean {
  return /(?:Z|[+-]\d{2}:?\d{2})$/i.test(iso.trim());
}

function instantMs(iso: string): number {
  if (hasZone(iso)) return Date.parse(iso);
  const p = parse(iso);
  return Date.UTC(p.year, p.month, p.day, p.hour, p.minute);
}

/** Whole minutes from `from` to `to`; negative when `to` is earlier. */
export function minutesBetween(from: string, to: string): number {
  const ms = instantMs(to) - instantMs(from);
  return Math.round(ms / 60_000);
}

/** "6 min", "1 h 5 min" */
export function formatMinutes(minutes: number): string {
  const value = Math.max(0, Math.round(minutes));
  if (value < 60) return `${value} min`;
  const hours = Math.floor(value / 60);
  const rest = value % 60;
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`;
}
