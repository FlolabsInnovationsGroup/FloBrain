"""
RFC 5545 recurrence (RRULE) for calendar events: a strict subset.

Supported parts::

    FREQ=DAILY|WEEKLY|MONTHLY   (required)
    INTERVAL=1..99
    BYDAY=MO,TU,...             (WEEKLY: weekdays; MONTHLY: ordinal days, e.g. 1MO, -1FR)
    COUNT=1..730  or  UNTIL=YYYYMMDD / YYYYMMDDTHHMMSSZ   (not both)

Anything else is rejected rather than ignored, so a rule we can't expand
correctly never reaches the database. Expansion is bounded by
``MAX_OCCURRENCES`` so a rule can't make a request loop for long.
"""
import calendar as _calendar
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

FREQUENCIES = ("DAILY", "WEEKLY", "MONTHLY")
WEEKDAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
MAX_INTERVAL = 99
MAX_COUNT = 730
# Hard cap on how many candidate occurrences one expansion walks through.
MAX_OCCURRENCES = 1000

_BYDAY_ITEM = re.compile(r"^([+-]?[1-5])?(MO|TU|WE|TH|FR|SA|SU)$")
_UNTIL_DATE = re.compile(r"^\d{8}$")
_UNTIL_UTC = re.compile(r"^\d{8}T\d{6}Z$")


class RecurrenceError(ValueError):
    pass


@dataclass
class Rule:
    freq: str
    interval: int = 1
    byday: list = field(default_factory=list)  # [(ordinal or None, weekday index)]
    count: int | None = None
    until: datetime | date | None = None  # aware UTC datetime, or date for all-day

    def to_string(self):
        parts = [f"FREQ={self.freq}"]
        if self.interval != 1:
            parts.append(f"INTERVAL={self.interval}")
        if self.byday:
            parts.append(
                "BYDAY="
                + ",".join(f"{o if o else ''}{WEEKDAYS[d]}" for o, d in self.byday)
            )
        if self.count is not None:
            parts.append(f"COUNT={self.count}")
        if self.until is not None:
            if isinstance(self.until, datetime):
                parts.append("UNTIL=" + self.until.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
            else:
                parts.append("UNTIL=" + self.until.strftime("%Y%m%d"))
        return ";".join(parts)


def get_zone(name):
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        raise RecurrenceError("Unknown time zone.")


def parse_rule(value, *, all_day=False, tz_name="UTC", end_time=None):
    """Parse and validate an RRULE value. Returns a ``Rule``.

    ``UNTIL`` is normalised: for timed events a date-only UNTIL means "through
    the end of that local day" and is stored as UTC (RFC 5545 requires UTC
    UNTIL when DTSTART has a TZID); for all-day events it stays a date.
    """
    if not isinstance(value, str):
        raise RecurrenceError("Recurrence must be a string.")
    text = value.strip()
    if text.upper().startswith("RRULE:"):
        text = text[6:]
    if not text or len(text) > 200:
        raise RecurrenceError("Recurrence must be a non-empty RRULE of at most 200 characters.")

    parts = {}
    for chunk in text.split(";"):
        if "=" not in chunk:
            raise RecurrenceError(f"Invalid recurrence part: {chunk[:20]!r}.")
        key, _, raw = chunk.partition("=")
        key = key.strip().upper()
        raw = raw.strip().upper()
        if key in parts:
            raise RecurrenceError(f"{key} appears more than once.")
        if key not in ("FREQ", "INTERVAL", "BYDAY", "COUNT", "UNTIL"):
            raise RecurrenceError(f"{key} is not supported.")
        parts[key] = raw

    freq = parts.get("FREQ")
    if freq not in FREQUENCIES:
        raise RecurrenceError("FREQ must be DAILY, WEEKLY or MONTHLY.")
    rule = Rule(freq=freq)

    if "INTERVAL" in parts:
        if not parts["INTERVAL"].isdigit() or not 1 <= int(parts["INTERVAL"]) <= MAX_INTERVAL:
            raise RecurrenceError(f"INTERVAL must be between 1 and {MAX_INTERVAL}.")
        rule.interval = int(parts["INTERVAL"])

    if "BYDAY" in parts:
        if freq == "DAILY":
            raise RecurrenceError("BYDAY is only supported with WEEKLY or MONTHLY.")
        seen = set()
        for item in parts["BYDAY"].split(","):
            match = _BYDAY_ITEM.match(item.strip())
            if not match:
                raise RecurrenceError(f"Invalid BYDAY value: {item[:10]!r}.")
            ordinal = int(match.group(1)) if match.group(1) else None
            if freq == "WEEKLY" and ordinal is not None:
                raise RecurrenceError("WEEKLY BYDAY takes plain weekdays, like MO,WE.")
            if freq == "MONTHLY" and ordinal is None:
                raise RecurrenceError("MONTHLY BYDAY needs an ordinal, like 1MO or -1FR.")
            if ordinal is not None and ordinal not in (1, 2, 3, 4, 5, -1):
                raise RecurrenceError("BYDAY ordinal must be 1 to 5 or -1.")
            entry = (ordinal, WEEKDAYS.index(match.group(2)))
            if entry not in seen:
                seen.add(entry)
                rule.byday.append(entry)
        if len(rule.byday) > 7:
            raise RecurrenceError("Too many BYDAY values.")

    if "COUNT" in parts and "UNTIL" in parts:
        raise RecurrenceError("Use COUNT or UNTIL, not both.")
    if "COUNT" in parts:
        if not parts["COUNT"].isdigit() or not 1 <= int(parts["COUNT"]) <= MAX_COUNT:
            raise RecurrenceError(f"COUNT must be between 1 and {MAX_COUNT}.")
        rule.count = int(parts["COUNT"])
    if "UNTIL" in parts:
        raw = parts["UNTIL"]
        try:
            if _UNTIL_DATE.match(raw):
                until_date = datetime.strptime(raw, "%Y%m%d").date()
                if all_day:
                    rule.until = until_date
                else:
                    zone = get_zone(tz_name)
                    local_end = datetime.combine(until_date, time(23, 59, 59), tzinfo=zone)
                    rule.until = local_end.astimezone(dt_timezone.utc)
            elif _UNTIL_UTC.match(raw):
                until_dt = datetime.strptime(raw, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt_timezone.utc)
                rule.until = until_dt.date() if all_day else until_dt
            else:
                raise ValueError
        except ValueError:
            raise RecurrenceError("UNTIL must be YYYYMMDD or YYYYMMDDTHHMMSSZ.")
    return rule


def _add_months(d, months):
    month_index = d.month - 1 + months
    return d.year + month_index // 12, month_index % 12 + 1


def _nth_weekday(year, month, ordinal, weekday):
    days_in_month = _calendar.monthrange(year, month)[1]
    if ordinal > 0:
        first = date(year, month, 1)
        offset = (weekday - first.weekday()) % 7
        day = 1 + offset + (ordinal - 1) * 7
        return date(year, month, day) if day <= days_in_month else None
    last = date(year, month, days_in_month)
    offset = (last.weekday() - weekday) % 7
    return last - timedelta(days=offset)


def _candidate_dates(rule, start, anchor=None):
    """Yield occurrence dates (in order, from ``start``) for the rule.

    ``anchor`` is the series' first date (default weekday / day of month);
    ``start`` may be a later, period-aligned point to skip ahead from.
    """
    anchor = anchor or start
    if rule.freq == "DAILY":
        step = timedelta(days=rule.interval)
        current = start
        while True:
            yield current
            current += step

    elif rule.freq == "WEEKLY":
        weekdays = sorted({d for _, d in rule.byday}) or [anchor.weekday()]
        week_start = start - timedelta(days=start.weekday())  # WKST=MO
        while True:
            for weekday in weekdays:
                candidate = week_start + timedelta(days=weekday)
                if candidate >= start:
                    yield candidate
            week_start += timedelta(weeks=rule.interval)

    else:  # MONTHLY
        months = 0
        while True:
            year, month = _add_months(date(start.year, start.month, 1), months)
            if rule.byday:
                found = sorted(
                    d
                    for d in (_nth_weekday(year, month, o, w) for o, w in rule.byday)
                    if d is not None
                )
            else:
                found = (
                    [date(year, month, anchor.day)]
                    if anchor.day <= _calendar.monthrange(year, month)[1]
                    else []  # RFC 5545: months without that day are skipped
                )
            for candidate in found:
                if candidate >= anchor:
                    yield candidate
            months += rule.interval


def _skip_ahead(rule, first, range_start):
    """A period-aligned date shortly before ``range_start`` to start walking from.

    Only for rules without COUNT (COUNT needs every occurrence counted from
    the first), so long-running open series still reach today's dates.
    """
    if rule.count is not None or range_start is None or range_start <= first:
        return first
    if rule.freq == "DAILY":
        periods = (range_start - first).days // rule.interval
        return first + timedelta(days=max(0, periods - 1) * rule.interval)
    if rule.freq == "WEEKLY":
        week0 = first - timedelta(days=first.weekday())
        periods = (range_start - week0).days // (7 * rule.interval)
        return week0 + timedelta(weeks=max(0, periods - 1) * rule.interval)
    months = (range_start.year - first.year) * 12 + range_start.month - first.month
    periods = months // rule.interval
    year, month = _add_months(date(first.year, first.month, 1), max(0, periods - 1) * rule.interval)
    return date(year, month, 1)


def event_bounds(event, on_date):
    """Aware (start, end) datetimes of ``event`` on a given local date."""
    zone = get_zone(event.timezone or "UTC")
    if event.all_day:
        start = datetime.combine(on_date, time.min, tzinfo=zone)
        return start, start + timedelta(days=1)
    start = datetime.combine(on_date, event.start_time, tzinfo=zone)
    end = datetime.combine(on_date, event.end_time, tzinfo=zone)
    if end <= start:  # crosses midnight
        end += timedelta(days=1)
    return start, end


def occurrence_dates(event, range_start=None, range_end=None):
    """Local dates on which ``event`` occurs, within [range_start, range_end] (dates, inclusive).

    Non-recurring events yield their own date (if in range).
    """
    if not event.recurrence:
        if (range_start is None or event.date >= range_start) and (
            range_end is None or event.date <= range_end
        ):
            yield event.date
        return

    try:
        rule = parse_rule(
            event.recurrence, all_day=event.all_day, tz_name=event.timezone or "UTC"
        )
    except RecurrenceError:
        # Stored rules are validated on write; a bad one only yields the first date.
        if (range_start is None or event.date >= range_start) and (
            range_end is None or event.date <= range_end
        ):
            yield event.date
        return

    begin = _skip_ahead(rule, event.date, range_start)
    emitted = 0
    for walked, candidate in enumerate(_candidate_dates(rule, begin, event.date)):
        if walked >= MAX_OCCURRENCES:
            return
        if rule.count is not None and emitted >= rule.count:
            return
        if rule.until is not None:
            if isinstance(rule.until, datetime):
                if event_bounds(event, candidate)[0] > rule.until:
                    return
            elif candidate > rule.until:
                return
        if range_end is not None and candidate > range_end:
            return
        emitted += 1
        if range_start is None or candidate >= range_start:
            yield candidate


def occurrences(event, range_start=None, range_end=None):
    """(local date, aware start, aware end) for each occurrence in range."""
    for on_date in occurrence_dates(event, range_start, range_end):
        start, end = event_bounds(event, on_date)
        yield on_date, start, end


def occurrences_between(event, start_dt, end_dt):
    """Occurrences overlapping the aware datetime window [start_dt, end_dt)."""
    # Pad the date window by a day either side to absorb timezone offsets.
    first = (start_dt - timedelta(days=2)).date()
    last = (end_dt + timedelta(days=2)).date()
    for on_date, start, end in occurrences(event, first, last):
        if start < end_dt and end > start_dt:
            yield on_date, start, end
