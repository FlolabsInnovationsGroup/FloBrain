"""
Masterclass API.

GET   /api/masterclasses/?search=&page=&page_size=   catalogue visible to me
GET   /api/masterclasses/{notion_id}/                one, with its Notion link
GET   /api/masterclasses/assigned-to-me/             mine, with status/progress
POST  /api/masterclasses/{notion_id}/assign/         leads/admins assign
PATCH /api/masterclasses/{notion_id}/progress/       I update my own progress

Masterclasses the caller cannot see answer 404, never 403, so their
existence is not revealed. Visibility rules live in masterclasses.access.
"""
from django.db import transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from activity.models import ActivityLog
from activity.signals import record
from flobrain.api_support import (
    authenticate,
    forbidden,
    paginate,
    unauthorized,
    V2WriteThrottle,
)
from flobrain.sanitize import clean_text
from teams.models import TeamMember
from users.directory_views import is_admin
from users.models import User

from .access import (
    assigned_rows,
    catalogue_masterclasses,
    lead_memberships,
    live_masterclasses,
    visible_masterclasses,
)
from .models import MasterclassAssignment
from .serializers import (
    MasterclassSerializer,
    MasterclassAssignmentSerializer,
    MasterclassAssignRequestSerializer,
    MasterclassProgressSerializer,
)


def _not_found(detail="Masterclass not found."):
    return Response({"detail": detail}, status=status.HTTP_404_NOT_FOUND)


def _activity_details(prefix, masterclass):
    # ActivityLog.details is returned as-is by the activity feed, and stored
    # names may contain markup (admin edits, fixtures), so clean it here.
    return f"{prefix}: {clean_text(masterclass.name, multiline=False)}"


def _team_for_activity(user, masterclass):
    """The FloBrain team to file an activity event under: preferably one
    linked to the masterclass in Notion, else any team of the user."""
    memberships = TeamMember.objects.filter(user=user).select_related("team")
    linked = memberships.filter(
        team__notion_team_id__in=masterclass.team_links.values("team_notion_id")
    ).first()
    membership = linked or memberships.order_by("joined_at").first()
    return membership.team if membership else None


class MasterclassListView(APIView):
    """GET /api/masterclasses/?search=&page=&page_size="""

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        queryset = catalogue_masterclasses(user).order_by("name", "notion_id")

        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(name__icontains=search[:200])

        items, meta, error = paginate(queryset, request)
        if error:
            return error

        return Response({
            "results": MasterclassSerializer(items, many=True).data,
            "pagination": meta,
        })


class MasterclassDetailView(APIView):
    """GET /api/masterclasses/{id}/"""

    def get(self, request, masterclass_id):
        user = authenticate(request)
        if not user:
            return unauthorized()

        masterclass = catalogue_masterclasses(user).filter(
            notion_id=masterclass_id
        ).first()
        if not masterclass:
            return _not_found()

        return Response(MasterclassSerializer(masterclass).data)


class AssignedMasterclassesView(APIView):
    """GET /api/masterclasses/assigned-to-me/

    Explicit assignment rows plus masterclasses linked in Notion to the
    caller's teams (which count as assigned even without a row)."""

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        results = []
        for masterclass, assignment, source in assigned_rows(user):
            if assignment is not None:
                item = MasterclassAssignmentSerializer(assignment).data
            else:
                # Team-linked only: no row yet, so report the defaults.
                item = {
                    "id": None,
                    "masterclass": MasterclassSerializer(masterclass).data,
                    "assigned_by_name": None,
                    "due_date": None,
                    "status": MasterclassAssignment.STATUS_NOT_STARTED,
                    "progress": 0,
                    "completed_at": None,
                }
            item["assignment_source"] = source
            results.append(item)

        return Response({
            "count": len(results),
            "results": results,
        })


class MasterclassAssignView(APIView):
    """POST /api/masterclasses/{id}/assign/  body {user_ids, due_date}

    Admins may assign any masterclass to any user. Team leads may assign any
    live masterclass, but only to members of teams they lead (that member
    check is the permission that protects users)."""

    throttle_classes = [V2WriteThrottle]

    def post(self, request, masterclass_id):
        user = authenticate(request)
        if not user:
            return unauthorized()

        admin = is_admin(user)
        led_team_ids = list(
            lead_memberships(user).values_list("team_id", flat=True)
        )

        # Role check, not an object check, so 403 is right here.
        if not admin and not led_team_ids:
            return forbidden(
                "Only workspace admins and team leads can assign masterclasses."
            )

        # The whole live catalogue, not just masterclasses linked to the
        # lead's teams: many FloBrain teams have no notion_team_id, and a lead
        # may want to assign something not yet linked to their team.
        masterclass = live_masterclasses().filter(
            notion_id=masterclass_id
        ).first()
        if not masterclass:
            return _not_found()

        serializer = MasterclassAssignRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"detail": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_ids = list(dict.fromkeys(serializer.validated_data["user_ids"]))
        # Omitting due_date on a re-assign keeps the existing one; sending
        # null clears it.
        due_date_given = "due_date" in serializer.validated_data
        due_date = serializer.validated_data.get("due_date")

        # Team each target is filed under in the activity log; for leads it
        # must be a team they lead, which is also the permission check.
        team_by_user = {}
        if admin:
            existing = set(
                User.objects.filter(id__in=user_ids).values_list("id", flat=True)
            )
            for membership in TeamMember.objects.filter(
                user_id__in=user_ids
            ).select_related("team").order_by("joined_at"):
                team_by_user.setdefault(membership.user_id, membership.team)
        else:
            memberships = TeamMember.objects.filter(
                user_id__in=user_ids, team_id__in=led_team_ids
            ).select_related("team").order_by("joined_at")
            for membership in memberships:
                team_by_user.setdefault(membership.user_id, membership.team)
            existing = set(team_by_user)

        if any(user_id not in existing for user_id in user_ids):
            # 404, not 403: don't reveal whether such users exist.
            return _not_found(
                "One or more users are not members of a team "
                "you are allowed to assign to."
            )

        created_count = 0
        updated_count = 0
        response_assignments = []

        with transaction.atomic():
            for user_id in user_ids:
                # get_or_create (not filter().first() + create()): when no
                # row exists there is nothing to lock, so a concurrent insert
                # (intern's first progress PATCH, another lead) would hit the
                # unique constraint. get_or_create inserts in a savepoint and
                # re-reads on IntegrityError instead of failing the batch.
                assignment, created = (
                    MasterclassAssignment.objects.select_for_update().get_or_create(
                        user_id=user_id,
                        masterclass=masterclass,
                        defaults={"assigned_by": user, "due_date": due_date},
                    )
                )

                if created:
                    created_count += 1
                    changed = True
                else:
                    # Re-assigning (or assigning a masterclass the user
                    # already recorded progress on) only updates who
                    # assigned it and the due date; progress is kept.
                    new_due = due_date if due_date_given else assignment.due_date
                    changed = (
                        assignment.due_date != new_due
                        or assignment.assigned_by_id != user.id
                    )
                    assignment.assigned_by = user
                    assignment.due_date = new_due
                    assignment.save(update_fields=["assigned_by", "due_date"])
                    updated_count += 1

                # Only log real changes, so re-submitting the same request
                # does not flood the activity feed.
                if changed:
                    record(
                        ActivityLog.TYPE_MASTERCLASS_ASSIGNED,
                        actor=user,
                        team=team_by_user.get(user_id),
                        target=assignment,
                        details=_activity_details(
                            "Assigned masterclass", masterclass
                        ),
                    )

                response_assignments.append(assignment)

        return Response(
            {
                "created": created_count,
                "updated": updated_count,
                "assignments": MasterclassAssignmentSerializer(
                    response_assignments,
                    many=True,
                ).data,
            },
            status=status.HTTP_200_OK,
        )


class MasterclassProgressView(APIView):
    """PATCH /api/masterclasses/{id}/progress/  body {status, progress}

    Always acts on the caller's own assignment (keyed on request user), so
    nobody can change another person's progress. Creates the row on first
    update for a team-linked masterclass."""

    throttle_classes = [V2WriteThrottle]

    def patch(self, request, masterclass_id):
        user = authenticate(request)
        if not user:
            return unauthorized()

        masterclass = visible_masterclasses(user).filter(
            notion_id=masterclass_id
        ).first()
        if not masterclass:
            return _not_found()

        serializer = MasterclassProgressSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"detail": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_status = serializer.validated_data["status"]
        new_progress = serializer.validated_data["progress"]

        with transaction.atomic():
            assignment, _ = MasterclassAssignment.objects.select_for_update().get_or_create(
                user=user,
                masterclass=masterclass,
            )

            was_completed = (
                assignment.status == MasterclassAssignment.STATUS_COMPLETED
            )
            assignment.status = new_status
            assignment.progress = new_progress

            # completed_at marks the first completion; repeating "completed"
            # keeps the original time, any other status clears it.
            if new_status == MasterclassAssignment.STATUS_COMPLETED:
                if not was_completed or assignment.completed_at is None:
                    assignment.completed_at = timezone.now()
            else:
                assignment.completed_at = None

            assignment.save()

        if new_status == MasterclassAssignment.STATUS_COMPLETED and not was_completed:
            record(
                ActivityLog.TYPE_MASTERCLASS_COMPLETED,
                actor=user,
                team=_team_for_activity(user, masterclass),
                target=assignment,
                details=_activity_details(
                    "Completed masterclass", masterclass
                ),
            )

        return Response(
            MasterclassAssignmentSerializer(assignment).data,
            status=status.HTTP_200_OK,
        )
