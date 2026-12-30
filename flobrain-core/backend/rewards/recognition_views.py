"""
GET  /api/recognitions/   the wall, the caller's totals and the most recognised
POST /api/recognitions/   nominate a teammate {nominee_id, category, title, message}

The GET body has the shape of RecognitionData in the website's
src/components/v2/leaderboard/types.ts.

Who sees what: anyone can register, so an account that no lead has added to a
team sees only recognitions it sent or received. Nominees follow the people
directory's rule (users.directory_views.directory_scope): admins and team leads
can nominate anyone, everyone else their own teammates.
"""
from django.conf import settings
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from chat.serializers import initials
from flobrain.api_support import (
    JWTUserRateThrottle,
    authenticate,
    conflict,
    error_response,
    paginate,
    unauthorized,
    validation_error,
)
from teams.models import TeamMember
from teams.permissions import can_create_teams
from time_tracking.periods import get_report_timezone, report_month
from users.directory_views import directory_scope
from users.models import User

from .models import FloCashTransaction, Recognition
from .serializers import NominationSerializer
from .services import (
    DuplicateNomination,
    NominationLimitReached,
    nominate,
    nominations_left,
    public_name,
    term_start,
)

MOST_RECOGNISED_COUNT = 5


def _local_date(moment):
    return moment.astimezone(get_report_timezone()).date().isoformat()


def _person(user):
    name = public_name(user)
    return {"id": str(user.id), "name": name, "initials": initials(name)}


def _teammate_ids(user):
    my_teams = TeamMember.objects.filter(user=user).values("team_id")
    return set(
        TeamMember.objects.filter(team_id__in=my_teams).values_list("user_id", flat=True)
    )


def _recognition_data(recognition, user, teammate_ids):
    return {
        "id": str(recognition.id),
        "recipient": {
            **_person(recognition.nominee),
            "isYou": recognition.nominee_id == user.id,
        },
        "title": recognition.title,
        "message": recognition.message,
        "nominatedBy": public_name(recognition.nominator),
        "sameTeam": recognition.nominee_id in teammate_ids,
        "category": recognition.category,
        "date": _local_date(recognition.created_at),
    }


def _your_totals(user):
    since = term_start()
    earned = FloCashTransaction.objects.filter(
        user=user, recognition__isnull=False, created_at__gte=since
    ).aggregate(total=Sum("amount"))["total"]
    return {
        "receivedThisTerm": Recognition.objects.filter(
            nominee=user, status=Recognition.STATUS_APPROVED, created_at__gte=since
        ).count(),
        "nominationsSent": Recognition.objects.filter(
            nominator=user, created_at__gte=since
        ).count(),
        "floCashEarned": earned or 0,
        "nominationsLeftThisWeek": nominations_left(user),
    }


def _most_recognised(recognitions):
    rows = list(
        recognitions.filter(created_at__gte=report_month().start)
        .order_by()
        .values("nominee")
        .annotate(count=Count("id"))
        .order_by("-count", "nominee__username", "nominee")[:MOST_RECOGNISED_COUNT]
    )
    users = User.objects.in_bulk([row["nominee"] for row in rows])
    return [{**_person(users[row["nominee"]]), "count": row["count"]} for row in rows]


class RecognitionView(APIView):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        teammate_ids = _teammate_ids(user)
        visible = Recognition.objects.filter(status=Recognition.STATUS_APPROVED)
        if not teammate_ids and not can_create_teams(user):
            visible = visible.filter(Q(nominee=user) | Q(nominator=user))

        items, meta, error = paginate(
            visible.select_related("nominee", "nominator").order_by("-created_at", "id"),
            request,
        )
        if error:
            return error

        return Response({
            "asOf": _local_date(timezone.now()),
            "recognitions": [_recognition_data(r, user, teammate_ids) for r in items],
            "pagination": meta,
            "you": _your_totals(user),
            "mostRecognised": _most_recognised(visible),
            "nominationReward": settings.RECOGNITION_FLO_CASH_REWARD,
        })

    def post(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        serializer = NominationSerializer(data=request.data)
        if not serializer.is_valid():
            return validation_error(serializer.errors)
        data = dict(serializer.validated_data)

        nominee_id = data.pop("nominee_id")
        if nominee_id == user.id:
            return validation_error({"nominee_id": "You can't nominate yourself."})
        # Same answer for "doesn't exist" and "not on your team", so this can't
        # be used to find out which accounts exist.
        nominee = directory_scope(user).filter(pk=nominee_id).first()
        if nominee is None:
            return validation_error({"nominee_id": "Choose someone on one of your teams."})

        try:
            recognition = nominate(user, nominee, **data)
        except DuplicateNomination:
            return conflict(
                "You already sent this nomination.", code="duplicate_nomination"
            )
        except NominationLimitReached:
            return error_response(
                f"You can send {settings.RECOGNITION_WEEKLY_LIMIT} nominations a week. "
                "Try again next week.",
                status.HTTP_429_TOO_MANY_REQUESTS,
                code="nomination_limit_reached",
            )

        return Response(
            {
                "recognition": _recognition_data(recognition, user, _teammate_ids(user)),
                "status": recognition.status,
                "nominationsLeftThisWeek": nominations_left(user),
            },
            status=status.HTTP_201_CREATED,
        )
