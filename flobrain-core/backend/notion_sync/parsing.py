"""
Turn Notion page objects into plain values.

Property names are matched after trimming and lower-casing, because the
Floffice Tasks database names its team relation " Team" (leading space).
Notion data is treated as untrusted: text is reduced to plain text and
truncated, URLs are only kept when they point at notion.so / notion.com.
"""
from datetime import date, datetime, timezone as dt_timezone
from urllib.parse import urlsplit

from django.utils.dateparse import parse_date, parse_datetime

from flobrain.sanitize import clean_text


def _props(page):
    raw = page.get("properties") or {}
    return {str(name).strip().lower(): value for name, value in raw.items()}


def prop(page, *names):
    props = _props(page)
    for name in names:
        value = props.get(name.strip().lower())
        if value is not None:
            return value
    return None


def _rich_text_to_plain(items, limit):
    text = "".join(
        (item or {}).get("plain_text", "") for item in (items or []) if isinstance(item, dict)
    )
    return clean_text(text)[:limit]


def title_of(page, limit=500):
    for value in (page.get("properties") or {}).values():
        if isinstance(value, dict) and value.get("type") == "title":
            return _rich_text_to_plain(value.get("title"), limit)
    return ""


def text_value(page, *names, limit=2000):
    value = prop(page, *names)
    if not isinstance(value, dict):
        return ""
    kind = value.get("type")
    if kind in ("rich_text", "title"):
        return _rich_text_to_plain(value.get(kind), limit)
    if kind in ("select", "status"):
        option = value.get(kind) or {}
        return clean_text(option.get("name", ""))[:limit]
    if kind == "email":
        return (value.get("email") or "").strip().lower()[:254]
    return ""


def number_value(page, *names):
    value = prop(page, *names)
    if not isinstance(value, dict):
        return None
    kind = value.get("type")
    if kind == "number":
        number = value.get("number")
    elif kind in ("rollup", "formula"):
        inner = value.get(kind) or {}
        number = inner.get("number") if inner.get("type") == "number" else None
    else:
        number = None
    if isinstance(number, bool) or not isinstance(number, (int, float)):
        return None
    return float(number)


def date_range(page, *names):
    """Return (start_date, end_date) as ``date`` objects (or None)."""
    value = prop(page, *names)
    if not isinstance(value, dict) or value.get("type") != "date":
        return None, None
    raw = value.get("date") or {}
    return _to_date(raw.get("start")), _to_date(raw.get("end"))


def datetime_value(page, *names):
    value = prop(page, *names)
    if not isinstance(value, dict) or value.get("type") != "date":
        return None
    raw = (value.get("date") or {}).get("start")
    return _to_datetime(raw)


def relation_ids(page, *names):
    value = prop(page, *names)
    if not isinstance(value, dict) or value.get("type") != "relation":
        return []
    ids = []
    for item in value.get("relation") or []:
        page_id = (item or {}).get("id")
        if isinstance(page_id, str) and _looks_like_id(page_id):
            ids.append(normalize_id(page_id))
    return ids


def people_emails(page, *names):
    value = prop(page, *names)
    if not isinstance(value, dict) or value.get("type") != "people":
        return []
    emails = []
    for person in value.get("people") or []:
        email = ((person or {}).get("person") or {}).get("email")
        if isinstance(email, str) and "@" in email:
            emails.append(email.strip().lower()[:254])
    return sorted(set(emails))


def page_timestamp(page, key):
    return _to_datetime(page.get(key))


def page_url(page):
    url = page.get("url") or ""
    host = urlsplit(url).netloc.lower()
    if urlsplit(url).scheme == "https" and (
        host == "notion.so" or host.endswith(".notion.so")
        or host == "notion.com" or host.endswith(".notion.com")
    ):
        return url[:500]
    return ""


def normalize_id(page_id):
    raw = page_id.replace("-", "").lower()
    return f"{raw[0:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:32]}"


def _looks_like_id(page_id):
    raw = page_id.replace("-", "")
    return len(raw) == 32 and all(c in "0123456789abcdefABCDEF" for c in raw)


def _to_date(raw):
    if not isinstance(raw, str):
        return None
    try:
        if "T" in raw:
            parsed = parse_datetime(raw)
            return parsed.date() if parsed else None
        parsed = parse_date(raw)
    except ValueError:
        return None
    return parsed if isinstance(parsed, date) else None


def _to_datetime(raw):
    if not isinstance(raw, str):
        return None
    from django.utils import timezone

    try:
        parsed = parse_datetime(raw)
    except ValueError:
        return None
    if isinstance(parsed, datetime):
        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed, dt_timezone.utc)
        return parsed
    try:
        day = parse_date(raw)
    except ValueError:
        return None
    if day is None:
        return None
    return timezone.make_aware(datetime(day.year, day.month, day.day), dt_timezone.utc)
