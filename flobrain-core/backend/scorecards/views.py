"""
Weekly intern scorecards for /leadership/scorecard.

GET  /api/scorecards/?week=YYYY-MM-DD&team_id=       interns to score this week
GET  /api/scorecards/{intern_id}/?week=&team_id=      one scorecard (live metrics)
PUT  /api/scorecards/{intern_id}/?week=&team_id=      save a draft
POST /api/scorecards/{intern_id}/submit/?week=&team_id=   submit (read-only after)

Who:
- leads of the intern's team, and admins, see and edit interns of that team;
- an intern may GET their own *submitted* scorecards;
- anyone else gets 404 (403 on the list for people who lead no team).

`week` is any day inside the week (report week from time_tracking.periods);
default the current week; no future weeks, at most 52 weeks back.
"""
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.db.models import Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import JWTUserRateThrottle, authenticate, forbidden, unauthorized
from flobrain.sanitize import clean_text
from teams.models import Team, TeamMember
from time_tracking.models import TimeEntry
from time_tracking.periods import report_week
from users.models import User

from .models import BLOCKS, DECISIONS, METRICS, RATING_VALUES, SECTIONS, Scorecard

MAX_WEEKS_BACK = 52
COMMENT_MAX = 1000
TEXT_MAX = 2000
UI_STATUS = {None: "Not started", Scorecard.STATUS_DRAFT: "Draft",
             Scorecard.STATUS_SUBMITTED: "Submitted"}
METRIC_INFO = {
    "deliverables": ("Deliverables shipped", "FloBrain"),
    "hours": ("Hours logged", "Time tracker"),
    "tasks": ("Tasks completed", "FloBrain"),
    "reviews": ("Code reviews", "GitHub"),
    "meetings": ("Meetings attended", "Calendar"),
    "flags": ("Flags raised", "FloBrain"),
}
TWO_PLACES = Decimal("0.01")


class _Http(Exception):
    def __init__(self, response):
        self.response = response


def _bad(errors):
    return _Http(Response(errors, status=status.HTTP_400_BAD_REQUEST))


def _not_found(detail="Not found."):
    return _Http(Response({"detail": detail}, status=status.HTTP_404_NOT_FOUND))


# ---------------- helpers ----------------

def _name(user):
    return user.username or user.email


def _is_admin(user):
    return user.roles.filter(name="admin").exists()


def _department(team):
    return team.department or team.name


def resolve_week(raw):
    current = report_week()
    if not raw:
        return current
    try:
        day = date.fromisoformat(raw)
    except (TypeError, ValueError):
        raise _bad({"week": ["Use a date in the format YYYY-MM-DD."]})
    week = report_week(day)
    if week.start_date > current.start_date:
        raise _bad({"week": ["Future weeks can't be scored."]})
    if week.start_date < current.start_date - timedelta(weeks=MAX_WEEKS_BACK):
        raise _bad({"week": [f"At most {MAX_WEEKS_BACK} weeks back."]})
    return week


def week_payload(week):
    s, e = week.start_date, week.end_date
    if s.year != e.year:
        label = f"{s:%b} {s.day}, {s.year} – {e:%b} {e.day}, {e.year}"
    else:
        label = f"{s:%b} {s.day} – {e:%b} {e.day}, {e.year}"
    return {"start": s.isoformat(), "end": e.isoformat(), "label": label}


def _parse_team_id(raw):
    if raw in (None, ""):
        return None
    if not str(raw).isdigit():
        raise _bad({"team_id": ["Must be an integer."]})
    return int(raw)


def led_teams(user):
    if _is_admin(user):
        return Team.objects.all()
    return Team.objects.filter(members__user=user, members__role="lead").distinct()


def _score(values):
    numbers = [int(v) for v in values if v in ("1", "2", "3", "4")]
    if not numbers:
        return None
    return (Decimal(sum(numbers)) / len(numbers)).quantize(TWO_PLACES, ROUND_HALF_UP)


def compute_scores(ratings):
    sections = {name: _score([ratings.get(b) for b in blocks]) for name, blocks in SECTIONS.items()}
    overall = _score([ratings.get(b) for b in BLOCKS])
    return overall, sections


def level_for(overall):
    if overall is None:
        return None
    if overall >= Decimal("3.5"):
        return "Exceeding"
    if overall >= Decimal("2.5"):
        return "Meeting"
    if overall >= Decimal("1.5"):
        return "Developing"
    return "Needs support"


def _num(value):
    return float(value) if value is not None else None


def hours_for(user_ids, week):
    rows = (
        TimeEntry.objects.filter(
            user_id__in=user_ids, status=TimeEntry.Status.COMPLETED,
            start_time__gte=week.start, start_time__lt=week.end,
        ).values("user_id").annotate(seconds=Sum("duration"))
    )
    return {r["user_id"]: round((r["seconds"] or 0) / 3600, 1) for r in rows}


def tracked_metrics(intern, week, decisions):
    from calendar_app.meetings import meetings_attended
    from tasks.models import Task, TaskComment, TaskProgressUpdate

    in_week = {"created_at__gte": week.start, "created_at__lt": week.end}
    deliverables = (
        TaskProgressUpdate.objects.filter(author=intern, attachments__isnull=False, **in_week)
        .distinct().count()
    )
    hours = hours_for([intern.id], week).get(intern.id, 0.0)
    tasks = Task.objects.filter(
        completed_by=intern, completed_at__gte=week.start, completed_at__lt=week.end
    ).count()
    flags = TaskComment.objects.filter(author=intern, kind="blocker", **in_week).count()
    meetings = meetings_attended(intern, week.start, week.end)
    values = {
        "deliverables": str(deliverables),
        "hours": f"{hours:g}h",
        "tasks": str(tasks),
        "reviews": None,
        "meetings": str(meetings),
        "flags": str(flags),
    }
    rows = []
    for metric_id in METRICS:
        label, source = METRIC_INFO[metric_id]
        row = {
            "id": metric_id,
            "metric": label,
            "source": source,
            "value": values[metric_id],
            "decision": decisions.get(metric_id),
        }
        if values[metric_id] is None:
            row["note"] = "not connected"
        rows.append(row)
    return rows


def rank_map(cards):
    """Competition ranking (1, 1, 3) by overall score among submitted cards."""
    scored = sorted(
        (c for c in cards if c.status == Scorecard.STATUS_SUBMITTED and c.overall_score is not None),
        key=lambda c: c.overall_score, reverse=True,
    )
    ranks, previous, rank = {}, None, 0
    for index, card in enumerate(scored, start=1):
        if card.overall_score != previous:
            rank, previous = index, card.overall_score
        ranks[card.id] = rank
    return ranks


# ---------------- payload validation ----------------

ALLOWED_KEYS = {"ratings", "comments", "decisions", "strengths", "focus"}


def validate_payload(data):
    if not isinstance(data, dict):
        raise _bad({"detail": "Send a JSON object."})
    errors, clean = {}, {}
    unknown = sorted(set(data) - ALLOWED_KEYS)
    if unknown:
        errors["unknown_fields"] = unknown

    def check_map(key, allowed_keys, check_value):
        if key not in data:
            return
        value = data[key]
        if not isinstance(value, dict):
            errors[key] = ["Must be an object."]
            return
        result, problems = {}, []
        for k, v in value.items():
            if k not in allowed_keys:
                problems.append(f"Unknown id '{clean_text(str(k), multiline=False)[:50]}'.")
                continue
            if v is None:
                continue
            ok, cleaned, message = check_value(v)
            if not ok:
                problems.append(f"{k}: {message}")
            elif cleaned != "":
                result[k] = cleaned
        if problems:
            errors[key] = problems
        else:
            clean[key] = result

    def rating(v):
        return (v in RATING_VALUES, v, f"must be one of {', '.join(RATING_VALUES)}.")

    def decision(v):
        return (v in DECISIONS, v, f"must be one of {', '.join(DECISIONS)}.")

    def comment(v):
        if not isinstance(v, str):
            return (False, None, "must be text.")
        text = clean_text(v)
        if len(text) > COMMENT_MAX:
            return (False, None, f"at most {COMMENT_MAX} characters.")
        return (True, text, "")

    check_map("ratings", BLOCKS, rating)
    check_map("comments", BLOCKS, comment)
    check_map("decisions", METRICS, decision)

    for key in ("strengths", "focus"):
        if key not in data:
            continue
        value = data[key]
        if value is None:
            value = ""
        if not isinstance(value, str):
            errors[key] = ["Must be text."]
            continue
        text = clean_text(value)
        if len(text) > TEXT_MAX:
            errors[key] = [f"At most {TEXT_MAX} characters."]
        else:
            clean[key] = text

    if errors:
        raise _bad(errors)
    return clean


def submit_problems(card, tracked):
    missing = {}
    unrated = [b for b in BLOCKS if b not in card.ratings]
    if unrated:
        missing["ratings"] = unrated
    need_comment = [b for b in BLOCKS
                    if card.ratings.get(b) in ("1", "4") and not card.comments.get(b)]
    if need_comment:
        missing["comments"] = need_comment
    undecided = [row["id"] for row in tracked
                 if row["value"] is not None and row["id"] not in card.decisions]
    if undecided:
        missing["decisions"] = undecided
    if not card.focus.strip():
        missing["focus"] = True
    return missing


# ---------------- access ----------------

def resolve_card_access(user, intern_id, team_id, *, write):
    """
    Return (mode, intern, team): mode "reviewer" or "self".
    Raises _Http 404 when the caller may not see this intern.
    """
    intern = User.objects.filter(id=intern_id).first()
    if intern is None:
        raise _not_found()
    memberships = TeamMember.objects.filter(
        user=intern, role="intern", team__in=led_teams(user)
    ).select_related("team").order_by("team__name", "team_id")
    if team_id is not None:
        memberships = memberships.filter(team_id=team_id)
    first = memberships.first()
    if first is not None:
        return "reviewer", intern, first.team
    if intern.id == user.id and not write:
        return "self", intern, None
    raise _not_found()


def detail_payload(card, intern, team, week, tracked_decisions=None):
    ratings = card.ratings if card else {}
    decisions = tracked_decisions if tracked_decisions is not None else (card.decisions if card else {})
    overall, sections = compute_scores(ratings)
    if card and card.status == Scorecard.STATUS_SUBMITTED:
        overall = card.overall_score

    history = []
    if team is not None:
        history = list(
            Scorecard.objects.filter(
                intern=intern, team=team, status=Scorecard.STATUS_SUBMITTED,
                week_start__lt=week.start_date,
            ).order_by("-week_start")[:3]
        )
    previous = history[0] if history else None
    delta = None
    if previous is not None and overall is not None and previous.overall_score is not None:
        delta = _num((overall - previous.overall_score).quantize(TWO_PLACES))
    trend = [
        {"week_start": c.week_start.isoformat(), "overall": _num(c.overall_score)}
        for c in reversed(history)
    ] + [{"week_start": week.start_date.isoformat(), "overall": _num(overall)}]

    rank = None
    if card and card.status == Scorecard.STATUS_SUBMITTED and team is not None:
        peers = list(Scorecard.objects.filter(
            team=team, week_start=week.start_date, status=Scorecard.STATUS_SUBMITTED))
        rank = rank_map(peers).get(card.id)

    return {
        "intern": {
            "id": str(intern.id),
            "name": _name(intern),
            "department": _department(team) if team else "",
        },
        "team_id": team.id if team else None,
        "week": week_payload(week),
        "status": UI_STATUS[card.status if card else None],
        "hours": hours_for([intern.id], week).get(intern.id, 0.0),
        "rank": rank,
        "tracked": tracked_metrics(intern, week, decisions),
        "ratings": ratings,
        "comments": card.comments if card else {},
        "strengths": card.strengths if card else "",
        "focus": card.focus if card else "",
        "summary": {
            "overall": _num(overall),
            "sections": {k: _num(v) for k, v in sections.items()},
            "level": level_for(overall),
            "delta_vs_last": delta,
            "trend": trend,
        },
        "submitted_at": card.submitted_at if card else None,
        "updated_at": card.updated_at if card else None,
    }


def load_card_for_read(user, intern_id, params):
    """
    Shared by the detail GET and the PDF export: returns (card, intern, team, week).
    A lead sees the card for their team (card may be None); an intern only
    sees their own submitted card; everyone else gets 404.
    """
    week = resolve_week(params.get("week"))
    team_id = _parse_team_id(params.get("team_id"))
    mode, intern, team = resolve_card_access(user, intern_id, team_id, write=False)
    if mode == "self":
        cards = Scorecard.objects.filter(
            intern=intern, week_start=week.start_date, status=Scorecard.STATUS_SUBMITTED
        ).select_related("team", "reviewer").order_by("team__name", "team_id")
        if team_id is not None:
            cards = cards.filter(team_id=team_id)
        card = cards.first()
        if card is None:
            raise _not_found()
        return card, intern, card.team, week
    card = (Scorecard.objects.filter(intern=intern, team=team, week_start=week.start_date)
            .select_related("reviewer").first())
    return card, intern, team, week


# ---------------- views ----------------

class _Base(APIView):
    def handle_exception(self, exc):
        if isinstance(exc, _Http):
            return exc.response
        return super().handle_exception(exc)


class ScorecardListView(_Base):
    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()
        teams = led_teams(user)
        if not teams.exists():
            return forbidden("Scorecards are only available to team leads.")
        week = resolve_week(request.query_params.get("week"))
        team_id = _parse_team_id(request.query_params.get("team_id"))
        if team_id is not None:
            teams = teams.filter(id=team_id)
            if not teams.exists():
                raise _not_found("Team not found.")

        memberships = (
            TeamMember.objects.filter(team__in=teams, role="intern")
            .select_related("user", "team").order_by("team__name", "team_id")
        )
        rows = {}
        for m in memberships:
            rows.setdefault(m.user_id, m)  # one row per intern: first team by name

        cards = {
            (c.intern_id, c.team_id): c
            for c in Scorecard.objects.filter(
                week_start=week.start_date, team__in=teams, intern_id__in=list(rows)
            )
        }
        chosen = [cards.get((uid, m.team_id)) for uid, m in rows.items()]
        ranks = rank_map([c for c in chosen if c is not None])
        hours = hours_for(list(rows), week)

        interns = []
        for uid, m in sorted(rows.items(), key=lambda kv: (_name(kv[1].user).lower(), str(kv[0]))):
            card = cards.get((uid, m.team_id))
            interns.append({
                "id": str(uid),
                "name": _name(m.user),
                "department": _department(m.team),
                "team_id": m.team_id,
                "status": UI_STATUS[card.status if card else None],
                "hours": hours.get(uid, 0.0),
                "rank": ranks.get(card.id) if card else None,
            })

        present = [c for c in chosen if c is not None]
        return Response({
            "week": week_payload(week),
            "stats": {
                "interns_to_score": len(interns),
                "submitted": sum(c.status == Scorecard.STATUS_SUBMITTED for c in present),
                "drafts": sum(c.status == Scorecard.STATUS_DRAFT for c in present),
                "flags_raised": sum(
                    sum(1 for d in c.decisions.values() if d == "flag") for c in present
                ),
            },
            "interns": interns,
        })


class ScorecardDetailView(_Base):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def get(self, request, intern_id):
        user = authenticate(request)
        if not user:
            return unauthorized()
        card, intern, team, week = load_card_for_read(user, intern_id, request.query_params)
        return Response(detail_payload(card, intern, team, week))

    def put(self, request, intern_id):
        user = authenticate(request)
        if not user:
            return unauthorized()
        week = resolve_week(request.query_params.get("week"))
        team_id = _parse_team_id(request.query_params.get("team_id"))
        _, intern, team = resolve_card_access(user, intern_id, team_id, write=True)
        clean = validate_payload(request.data)
        with transaction.atomic():
            card = (
                Scorecard.objects.select_for_update()
                .filter(intern=intern, team=team, week_start=week.start_date).first()
            )
            if card is None:
                try:
                    with transaction.atomic():
                        card = Scorecard.objects.create(
                            intern=intern, team=team, week_start=week.start_date, reviewer=user
                        )
                except IntegrityError:
                    card = Scorecard.objects.select_for_update().get(
                        intern=intern, team=team, week_start=week.start_date
                    )
            if card.status == Scorecard.STATUS_SUBMITTED:
                return Response({"detail": "This scorecard was submitted and can't be changed."},
                                status=status.HTTP_409_CONFLICT)
            for key, value in clean.items():
                setattr(card, key, value)
            card.reviewer = user
            card.save()
        return Response(detail_payload(card, intern, team, week))


class ScorecardSubmitView(_Base):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def post(self, request, intern_id):
        user = authenticate(request)
        if not user:
            return unauthorized()
        week = resolve_week(request.query_params.get("week"))
        team_id = _parse_team_id(request.query_params.get("team_id"))
        _, intern, team = resolve_card_access(user, intern_id, team_id, write=True)
        clean = validate_payload(request.data or {})
        with transaction.atomic():
            card = (
                Scorecard.objects.select_for_update()
                .filter(intern=intern, team=team, week_start=week.start_date).first()
            )
            if card is not None and card.status == Scorecard.STATUS_SUBMITTED:
                return Response({"detail": "This scorecard was already submitted."},
                                status=status.HTTP_409_CONFLICT)
            if card is None:
                card = Scorecard(intern=intern, team=team, week_start=week.start_date)
            for key, value in clean.items():
                setattr(card, key, value)
            tracked = tracked_metrics(intern, week, card.decisions)
            missing = submit_problems(card, tracked)
            if missing:
                return Response(
                    {"detail": "Before you submit: rate every metric, add a comment for each "
                               "1 or 4, confirm or flag every number, and add a focus.",
                     "missing": missing},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            overall, sections = compute_scores(card.ratings)
            card.overall_score = overall
            card.work_score = sections["work"]
            card.growth_score = sections["growth"]
            card.people_score = sections["people"]
            card.status = Scorecard.STATUS_SUBMITTED
            card.submitted_at = timezone.now()
            card.reviewer = user
            try:
                with transaction.atomic():
                    card.save()
            except IntegrityError:
                return Response({"detail": "This scorecard changed meanwhile. Reload and try again."},
                                status=status.HTTP_409_CONFLICT)
        return Response(detail_payload(card, intern, team, week))


class ScorecardPdfView(_Base):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def get(self, request, intern_id):
        from .pdf import pdf_filename, render_scorecard_pdf

        user = authenticate(request)
        if not user:
            return unauthorized()
        card, intern, team, week = load_card_for_read(user, intern_id, request.query_params)
        payload = detail_payload(card, intern, team, week)
        reviewer = card.reviewer if card is not None else None
        content = render_scorecard_pdf(
            payload, team_name=team.name if team else "",
            reviewer_name=_name(reviewer) if reviewer else "",
        )
        response = HttpResponse(content, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="{pdf_filename(payload["intern"]["name"], week.start_date)}"'
        )
        response["Cache-Control"] = "no-store"
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "sandbox; default-src 'none'"
        return response
