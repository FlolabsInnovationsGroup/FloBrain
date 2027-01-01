"""Meeting recording list, detail and authenticated playback APIs."""

import logging
import mimetypes
from datetime import datetime, time, timedelta
from pathlib import PurePosixPath

from django.core.files.storage import default_storage
from django.db.models import Q
from django.http import FileResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    extend_schema,
    OpenApiResponse,
)

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from calendar_app.models import CalendarEvent, MeetingAttendee
from teams.models import Team, TeamMember
from users.display import public_name

from flobrain.api_support import (
    authenticate,
    not_found,
    unauthorized,
    validation_error,
    server_error,
)

from .models import MeetingRecording


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------
# Visibility
# ---------------------------------------------------------------------

def _visible_recording_events(user):
    """
    Meetings organized by, invited to without declining,
    or belonging to one of the user's teams.
    """

    team_ids = TeamMember.objects.filter(
        user=user,
    ).values_list("team_id", flat=True)

    attendee_event_ids = (
        MeetingAttendee.objects.filter(
            user=user,
        )
        .exclude(
            response_status=MeetingAttendee.DECLINED,
        )
        .values_list("event_id", flat=True)
    )

    return (
        CalendarEvent.objects.filter(
            event_type=CalendarEvent.TYPE_MEETING,
        )
        .filter(
            Q(owner=user)
            | Q(id__in=attendee_event_ids)
            | Q(team_id__in=team_ids)
        )
    )


def _get_visible_recording(recording_id, user):
    """Return a recording only when its meeting is visible to the user."""

    return (
        MeetingRecording.objects
        .select_related(
            "event",
            "host",
            "team",
        )
        .filter(
            pk=recording_id,
            event__in=_visible_recording_events(user),
        )
        .first()
    )


# ---------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------

class RecordingListQuerySerializer(serializers.Serializer):
    range = serializers.ChoiceField(
        choices=["today", "week", "month", "custom"],
        default="month",
        required=False,
    )

    sort = serializers.ChoiceField(
        choices=["newest", "oldest"],
        default="newest",
        required=False,
    )

    team = serializers.PrimaryKeyRelatedField(
        queryset=Team.objects.all(),
        required=False,
    )

    search = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=200,
    )

    limit = serializers.IntegerField(
        required=False,
        default=20,
        min_value=1,
        max_value=100,
    )

    offset = serializers.IntegerField(
        required=False,
        default=0,
        min_value=0,
    )


class RecordingHostSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.SerializerMethodField()

    def get_name(self, user) -> str:
        return public_name(user)


class MeetingRecordingSerializer(serializers.ModelSerializer):
    title = serializers.CharField(
        source="event.title",
        read_only=True,
    )

    host = RecordingHostSerializer(read_only=True)

    team = serializers.SerializerMethodField()

    class Meta:
        model = MeetingRecording
        fields = [
            "id",
            "title",
            "host",
            "team",
            "recorded_at",
            "duration_seconds",
            "participant_count",
            "summary",
            "summary_status",
        ]

    def get_team(self, recording) -> dict | None:
        if not recording.team:
            return None

        return {
            "id": str(recording.team_id),
            "name": recording.team.name,
            "color": recording.team.color,
        }


class MeetingRecordingDetailSerializer(MeetingRecordingSerializer):
    occurrence_start = serializers.DateTimeField(
        read_only=True,
    )

    event_id = serializers.IntegerField(
        read_only=True,
    )

    transcript_available = serializers.SerializerMethodField()

    class Meta(MeetingRecordingSerializer.Meta):
        fields = MeetingRecordingSerializer.Meta.fields + [
            "event_id",
            "occurrence_start",
            "transcript_available",
            "created_at",
        ]

    def get_transcript_available(self, recording) -> bool:
        return bool(recording.transcript_key)


# ---------------------------------------------------------------------
# Query helpers
# ---------------------------------------------------------------------

ALLOWED_LIST_PARAMS = {
    "range",
    "from",
    "to",
    "team",
    "sort",
    "search",
    "limit",
    "offset",
}


def _parse_aware_datetime(value, field_name):
    """Parse an ISO-8601 datetime and require its timezone."""

    parsed = parse_datetime(value)

    if parsed is None or not timezone.is_aware(parsed):
        raise ValueError(
            f"{field_name} must be a valid ISO-8601 datetime "
            "with timezone."
        )

    return parsed


def _start_of_day(day):
    """Return timezone-aware midnight for a local date."""

    return timezone.make_aware(
        datetime.combine(day, time.min),
        timezone.get_current_timezone(),
    )


def _recording_date_bounds(params, range_name):
    """Return lower and upper datetime bounds for the requested range."""

    today = timezone.localdate()

    if range_name == "today":
        return (
            _start_of_day(today),
            _start_of_day(today + timedelta(days=1)),
            False,
        )

    if range_name == "week":
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=7)

        return (
            _start_of_day(start_date),
            _start_of_day(end_date),
            False,
        )

    if range_name == "month":
        start_date = today.replace(day=1)

        if start_date.month == 12:
            end_date = start_date.replace(
                year=start_date.year + 1,
                month=1,
            )
        else:
            end_date = start_date.replace(
                month=start_date.month + 1,
            )

        return (
            _start_of_day(start_date),
            _start_of_day(end_date),
            False,
        )

    # Custom range.
    from_value = params.get("from")
    to_value = params.get("to")

    if not from_value or not to_value:
        raise ValueError(
            "Both from and to are required for a custom range."
        )

    lower = _parse_aware_datetime(from_value, "from")
    upper = _parse_aware_datetime(to_value, "to")

    if lower > upper:
        raise ValueError(
            "'from' must be before or equal to 'to'."
        )

    return lower, upper, True


def _recording_list_queryset(user, filters):
    """Build a filtered queryset of recordings visible to the user."""

    queryset = (
        MeetingRecording.objects
        .filter(
            event__in=_visible_recording_events(user),
        )
        .select_related(
            "event",
            "host",
            "team",
        )
    )

    lower, upper, inclusive_end = filters["date_bounds"]

    if lower:
        queryset = queryset.filter(
            recorded_at__gte=lower,
        )

    if upper:
        if inclusive_end:
            queryset = queryset.filter(
                recorded_at__lte=upper,
            )
        else:
            queryset = queryset.filter(
                recorded_at__lt=upper,
            )

    if filters.get("team"):
        queryset = queryset.filter(
            team_id=filters["team"].pk,
        )

    search = filters.get("search", "").strip()

    if search:
        queryset = queryset.filter(
            Q(event__title__icontains=search)
            | Q(summary__icontains=search)
        )

    if filters["sort"] == "oldest":
        queryset = queryset.order_by(
            "recorded_at",
            "id",
        )
    else:
        queryset = queryset.order_by(
            "-recorded_at",
            "-id",
        )

    return queryset


# ---------------------------------------------------------------------
# GET /api/meetings/recordings/
# ---------------------------------------------------------------------

class MeetingRecordingListView(APIView):

    @extend_schema(
        operation_id="meeting_recording_list",
        parameters=[RecordingListQuerySerializer],
        responses={
            200: OpenApiResponse(
                description="Paginated meeting recordings.",
            ),
            400: OpenApiResponse(
                description="Invalid filters.",
            ),
            401: OpenApiResponse(
                description="Authentication required.",
            ),
        },
        description=(
            "List recordings visible to the authenticated user. "
            "Supports today, week, month and custom date ranges, "
            "team filtering, search, sorting and offset pagination."
        ),
    )
    def get(self, request):
        user = authenticate(request)

        if not user:
            return unauthorized()

        params = request.query_params

        unknown = set(params.keys()) - ALLOWED_LIST_PARAMS

        if unknown:
            return validation_error({
                "query": [
                    "Unknown query parameter(s): "
                    + ", ".join(sorted(unknown))
                ],
            })

        query_serializer = RecordingListQuerySerializer(
            data=params,
        )

        if not query_serializer.is_valid():
            return validation_error(
                query_serializer.errors,
            )

        values = query_serializer.validated_data

        if values["range"] != "custom" and (
            params.get("from") or params.get("to")
        ):
            return validation_error({
                "date_range": [
                    "from and to are only accepted "
                    "with range=custom.",
                ],
            })

        try:
            lower, upper, inclusive_end = _recording_date_bounds(
                params,
                values["range"],
            )
        except ValueError as exc:
            return validation_error({
                "date_range": [str(exc)],
            })

        filters = {
            "date_bounds": (
                lower,
                upper,
                inclusive_end,
            ),
            "team": values.get("team"),
            "sort": values["sort"],
            "search": values.get("search", ""),
        }

        queryset = _recording_list_queryset(
            user,
            filters,
        )

        total = queryset.count()

        offset = values["offset"]
        limit = values["limit"]

        page = list(
            queryset[offset:offset + limit]
        )

        next_offset = (
            offset + limit
            if offset + limit < total
            else None
        )

        return Response({
            "items": MeetingRecordingSerializer(
                page,
                many=True,
            ).data,
            "pagination": {
                "limit": limit,
                "offset": offset,
                "total": total,
                "next_offset": next_offset,
            },
        })


# ---------------------------------------------------------------------
# GET /api/meetings/recordings/<id>/
# ---------------------------------------------------------------------

class MeetingRecordingDetailView(APIView):

    @extend_schema(
        operation_id="meeting_recording_detail",
        responses={
            200: MeetingRecordingDetailSerializer,
            401: OpenApiResponse(
                description="Authentication required.",
            ),
            404: OpenApiResponse(
                description="Recording not found.",
            ),
        },
        description=(
            "Get details of an accessible meeting recording."
        ),
    )
    def get(self, request, recording_id):
        user = authenticate(request)

        if not user:
            return unauthorized()

        recording = _get_visible_recording(
            recording_id,
            user,
        )

        if recording is None:
            return not_found(
                "Recording not found.",
            )

        return Response(
            MeetingRecordingDetailSerializer(
                recording,
            ).data,
        )


# ---------------------------------------------------------------------
# GET /api/meetings/recordings/<id>/play/
# ---------------------------------------------------------------------

class MeetingRecordingPlayView(APIView):

    @extend_schema(
        operation_id="meeting_recording_play",
        responses={
            200: OpenApiTypes.BINARY,
            401: OpenApiResponse(
                description="Authentication required.",
            ),
            404: OpenApiResponse(
                description="Recording not found.",
            ),
            500: OpenApiResponse(
                description="Unable to stream recording.",
            ),
        },
        description=(
            "Stream a private recording through the authenticated API "
            "after checking meeting visibility. The storage bucket "
            "remains private."
        ),
    )
    def get(self, request, recording_id):
        user = authenticate(request)

        if not user:
            return unauthorized()

        recording = _get_visible_recording(
            recording_id,
            user,
        )

        if recording is None:
            return not_found(
                "Recording not found.",
            )

        try:
            file_handle = default_storage.open(
                recording.storage_key,
                "rb",
            )

            content_type = (
                mimetypes.guess_type(
                    recording.storage_key,
                )[0]
                or "application/octet-stream"
            )

            filename = PurePosixPath(
                recording.storage_key,
            ).name or f"meeting-recording-{recording.pk}"

            response = FileResponse(
                file_handle,
                content_type=content_type,
                as_attachment=False,
                filename=filename,
            )

            response["Cache-Control"] = "private, no-store"
            response["X-Content-Type-Options"] = "nosniff"

            return response

        except FileNotFoundError:
            logger.warning(
                "Recording file not found for recording %s.",
                recording.pk,
            )
            return not_found(
                "Recording file not found.",
            )

        except Exception:
            logger.exception(
                "Failed to stream meeting recording %s.",
                recording.pk,
            )
            return server_error()