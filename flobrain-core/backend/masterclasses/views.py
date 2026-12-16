from django.db import transaction
from django.db.models import Q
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
from notion_sync.models import NotionMasterclass
from teams.models import Team, TeamMember
from users.directory_views import is_admin
from users.models import User

from .models import MasterclassAssignment
from .serializers import (
    MasterclassSerializer,
    MasterclassAssignmentSerializer,
    MasterclassAssignRequestSerializer,
    MasterclassProgressSerializer,
)


def _user_team_ids(user):
    """Return the Notion team IDs for teams the user belongs to."""
    return list(
        Team.objects.filter(
            members__user=user,
            notion_team_id__isnull=False,
        ).exclude(
            notion_team_id=""
        ).values_list("notion_team_id", flat=True).distinct()
    )


def _lead_team_ids(user):
    """Return the Notion team IDs for teams led by this user."""
    return list(
        Team.objects.filter(
            members__user=user,
            members__role="lead",
            notion_team_id__isnull=False,
        ).exclude(
            notion_team_id=""
        ).values_list("notion_team_id", flat=True).distinct()
    )


def _visible_masterclasses(user):
    """Masterclasses accessible through team links or explicit assignments."""
    if is_admin(user):
        return NotionMasterclass.objects.all().distinct()

    team_ids = _user_team_ids(user)

    return NotionMasterclass.objects.filter(
        Q(team_links__team_notion_id__in=team_ids)
        | Q(assignments__user=user)
    ).distinct()


def _assignment_payload(assignment):
    return MasterclassAssignmentSerializer(assignment).data


class MasterclassListView(APIView):
    """GET /api/masterclasses/?search=&page=&page_size="""

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        queryset = _visible_masterclasses(user).order_by("name")

        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(name__icontains=search)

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

        masterclass = _visible_masterclasses(user).filter(
            notion_id=masterclass_id
        ).first()

        if not masterclass:
            return Response(
                {"detail": "Masterclass not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(MasterclassSerializer(masterclass).data)


class AssignedMasterclassesView(APIView):
    """GET /api/masterclasses/assigned-to-me/"""

    def get(self, request):
        user = authenticate(request)
        if not user:
            return unauthorized()

        # Explicit assignment records, including their saved progress.
        assignments = MasterclassAssignment.objects.filter(
            user=user
        ).select_related(
            "masterclass",
            "assigned_by",
        )

        assignment_by_masterclass = {
            assignment.masterclass_id: assignment
            for assignment in assignments
        }

        # Notion team links also count as assignments, even without a
        # MasterclassAssignment database row.
        team_ids = _user_team_ids(user)

        linked_masterclasses = NotionMasterclass.objects.filter(
            team_links__team_notion_id__in=team_ids
        ).distinct().order_by("name")

        results = []

        for assignment in assignments:
            results.append({
                **_assignment_payload(assignment),
                "assignment_source": "explicit",
            })

        for masterclass in linked_masterclasses:
            if masterclass.notion_id in assignment_by_masterclass:
                continue

            results.append({
                "id": None,
                "masterclass": MasterclassSerializer(masterclass).data,
                "assigned_by_name": None,
                "due_date": None,
                "status": MasterclassAssignment.STATUS_NOT_STARTED,
                "progress": 0,
                "completed_at": None,
                "assignment_source": "notion_team",
            })

        results.sort(
            key=lambda item: (
                item["masterclass"]["name"].lower()
            )
        )

        return Response({
            "count": len(results),
            "results": results,
        })


class MasterclassAssignView(APIView):
    """POST /api/masterclasses/{id}/assign/"""

    throttle_classes = [V2WriteThrottle]

    def post(self, request, masterclass_id):
        user = authenticate(request)
        if not user:
            return unauthorized()

        admin = is_admin(user)
        lead_team_ids = _lead_team_ids(user)

        if not admin and not lead_team_ids:
            return forbidden(
                "Only workspace admins and team leads can assign masterclasses."
            )

        masterclass = NotionMasterclass.objects.filter(
            notion_id=masterclass_id
        ).first()

        if not masterclass:
            return Response(
                {"detail": "Masterclass not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not admin:
            # A lead can only assign a masterclass linked to a team they lead.
            if not masterclass.team_links.filter(
                team_notion_id__in=lead_team_ids
            ).exists():
                return Response(
                    {"detail": "Masterclass not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        serializer = MasterclassAssignRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"detail": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_ids = list(dict.fromkeys(serializer.validated_data["user_ids"]))
        due_date = serializer.validated_data.get("due_date")

        # A lead may only assign to users in teams they lead.
        memberships = TeamMember.objects.filter(
            user_id__in=user_ids
        ).select_related("team", "user")

        if not admin:
            memberships = memberships.filter(
                team__notion_team_id__in=lead_team_ids
            )

        memberships_by_user = {}
        for membership in memberships:
            memberships_by_user.setdefault(
                membership.user_id, membership
            )

        missing_ids = [
            user_id for user_id in user_ids
            if user_id not in memberships_by_user
        ]

        if missing_ids:
            return Response(
                {
                    "detail": (
                        "One or more users are not members of a team "
                        "you are allowed to assign to."
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        created_count = 0
        updated_count = 0
        response_assignments = []

        with transaction.atomic():
            for user_id in user_ids:
                membership = memberships_by_user[user_id]

                assignment, created = (
                    MasterclassAssignment.objects.update_or_create(
                        user_id=user_id,
                        masterclass=masterclass,
                        defaults={
                            "assigned_by": user,
                            "due_date": due_date,
                        },
                    )
                )

                if created:
                    created_count += 1
                else:
                    updated_count += 1

                record(
                    ActivityLog.TYPE_MASTERCLASS_ASSIGNED,
                    actor=user,
                    team=membership.team,
                    target=assignment,
                    details=(
                        f"Assigned masterclass: {masterclass.name}"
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
    """PATCH /api/masterclasses/{id}/progress/"""

    throttle_classes = [V2WriteThrottle]

    def patch(self, request, masterclass_id):
        user = authenticate(request)
        if not user:
            return unauthorized()

        masterclass = _visible_masterclasses(user).filter(
            notion_id=masterclass_id
        ).first()

        if not masterclass:
            return Response(
                {"detail": "Masterclass not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = MasterclassProgressSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"detail": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_status = serializer.validated_data["status"]
        new_progress = serializer.validated_data["progress"]

        assignment, _ = MasterclassAssignment.objects.get_or_create(
            user=user,
            masterclass=masterclass,
            defaults={
                "status": MasterclassAssignment.STATUS_NOT_STARTED,
                "progress": 0,
            },
        )

        was_completed = (
            assignment.status == MasterclassAssignment.STATUS_COMPLETED
        )

        assignment.status = new_status
        assignment.progress = new_progress

        if new_status == MasterclassAssignment.STATUS_COMPLETED:
            if not was_completed:
                assignment.completed_at = timezone.now()
        else:
            assignment.completed_at = None

        assignment.save()

        if (
            new_status == MasterclassAssignment.STATUS_COMPLETED
            and not was_completed
        ):
            team = Team.objects.filter(
                members__user=user,
                notion_team_id__in=masterclass.team_links.values(
                    "team_notion_id"
                ),
            ).first()

            record(
                ActivityLog.TYPE_MASTERCLASS_COMPLETED,
                actor=user,
                team=team,
                target=assignment,
                details=(
                    f"Completed masterclass: {masterclass.name}"
                ),
            )

        return Response(
            MasterclassAssignmentSerializer(assignment).data,
            status=status.HTTP_200_OK,
        )
