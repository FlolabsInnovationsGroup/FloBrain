
"""
Projects (V2 leadership screens).

  GET    /api/projects/?team_id=&status=&search=   projects on my teams (admins: all)
  POST   /api/projects/                            create (team lead or admin)
  GET    /api/projects/{id}/                       detail with goals, milestones, timeline
  PATCH  /api/projects/{id}/                       edit (team lead, project lead, creator, admin)
  DELETE /api/projects/{id}/                       delete (team lead or admin)

  POST   /api/projects/{id}/goals/                 {label}
  PATCH  /api/projects/{id}/goals/{goal_id}/       {label?, done?}
  DELETE /api/projects/{id}/goals/{goal_id}/
  POST   /api/projects/{id}/milestones/            {label, progress?, target_date?}
  PATCH  /api/projects/{id}/milestones/{ms_id}/    {label?, progress?, target_date?}
  DELETE /api/projects/{id}/milestones/{ms_id}/

Projects outside the caller's teams are 404 so their ids don't leak.
Project creators can also access their own projects.
"""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from flobrain.api_support import (
    JWTUserRateThrottle,
    authenticate,
    unauthorized,
    paginate,
)
from flobrain.sanitize import clean_text
from teams.models import Team, TeamMember

from .models import Project, ProjectGoal, ProjectMilestone
from .serializers import (
    MAX_GOALS,
    MAX_MILESTONES,
    GoalWriteSerializer,
    MilestoneWriteSerializer,
    ProjectWriteSerializer,
    goal_data,
    milestone_data,
    project_detail,
    project_row,
)


def _is_admin(user):
    return user.roles.filter(name="admin").exists()


def accessible_projects(user):
    """
    Return projects accessible to the caller.

    Admins can access every project.
    Team members can access projects belonging to their teams.
    Project creators can access projects they created, even if they
    are no longer members of the project's team.
    """
    qs = Project.objects.select_related(
        "team",
        "team_lead",
        "created_by",
    )

    if _is_admin(user):
        return qs

    team_ids = TeamMember.objects.filter(
        user=user,
    ).values_list("team_id", flat=True)

    return qs.filter(
        Q(team_id__in=team_ids)
        | Q(created_by=user)
    ).distinct()


def _is_team_lead(user, team_id):
    return TeamMember.objects.filter(
        team_id=team_id,
        user=user,
        role="lead",
    ).exists()


def can_manage(user, project):
    """
    Create/delete-level rights:
    a lead of the project's team, or an admin.
    """
    return (
        _is_admin(user)
        or _is_team_lead(user, project.team_id)
    )


def can_edit(user, project):
    """
    A project can be edited by:
    - an admin
    - a team lead
    - the assigned project lead
    - the original project creator
    """
    return (
        can_manage(user, project)
        or project.team_lead_id == user.id
        or project.created_by_id == user.id
    )


def _forbidden(detail):
    return Response(
        {"detail": detail},
        status=status.HTTP_403_FORBIDDEN,
    )


def _bad(errors):
    return Response(
        errors,
        status=status.HTTP_400_BAD_REQUEST,
    )


class _WriteView(APIView):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"


class ProjectListCreateView(_WriteView):

    def get(self, request):
        user = authenticate(request)

        if not user:
            return unauthorized()

        qs = accessible_projects(user)
        params = request.query_params
        errors = {}

        # Team filter
        team_id = params.get("team_id")

        if team_id:
            if not team_id.isdigit():
                errors["team_id"] = ["Must be an integer."]
            else:
                team = Team.objects.filter(
                    id=int(team_id)
                ).first()

                # Missing or inaccessible teams return 404.
                if not team or not (
                    _is_admin(user)
                    or TeamMember.objects.filter(
                        team=team,
                        user=user,
                    ).exists()
                ):
                    return Response(
                        {"detail": "Not found."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                qs = qs.filter(team_id=team.id)

        # Status filter
        status_value = params.get("status")

        if status_value:
            if status_value not in dict(Project.STATUS_CHOICES):
                errors["status"] = [
                    "Must be on_track, at_risk or completed."
                ]
            else:
                qs = qs.filter(status=status_value)

        # Search project name
        search = clean_text(
            params.get("search", ""),
            multiline=False,
        )

        if len(search) > 100:
            errors["search"] = [
                "At most 100 characters."
            ]
        elif search:
            qs = qs.filter(
                name__icontains=search,
            )

        if errors:
            return _bad(errors)

        qs = qs.prefetch_related(
            "milestones",
            "members",
        ).order_by("id")

        # Pagination
        items, meta, error = paginate(
            qs,
            request,
            default_size=25,
            max_size=100,
        )

        if error:
            return error

        return Response({
            "results": [
                project_row(project)
                for project in items
            ],
            "pagination": meta,
        })

    def post(self, request):
        user = authenticate(request)

        if not user:
            return unauthorized()

        raw_team = (
            request.data.get("team_id")
            if hasattr(request.data, "get")
            else None
        )

        team = None

        if isinstance(raw_team, int) or (
            isinstance(raw_team, str)
            and raw_team.isdigit()
        ):
            team = Team.objects.filter(
                id=int(raw_team)
            ).first()

            # Teams the caller cannot see are reported
            # exactly like missing teams.
            if team and not (
                _is_admin(user)
                or TeamMember.objects.filter(
                    team=team,
                    user=user,
                ).exists()
            ):
                team = None

            if team is None:
                return _bad({
                    "team_id": ["Team not found."]
                })

        serializer = ProjectWriteSerializer(
            data=request.data,
            team=team,
        )

        if not serializer.is_valid():
            return _bad(serializer.errors)

        if not (
            _is_admin(user)
            or _is_team_lead(user, team.id)
        ):
            return _forbidden(
                "Only team leads can create projects."
            )

        project = serializer.save_project(
            user=user,
        )

        return Response(
            project_detail(
                project,
                can_edit=True,
                can_delete=True,
            ),
            status=status.HTTP_201_CREATED,
        )


class ProjectDetailView(_WriteView):

    def _project(self, request, project_id):
        user = authenticate(request)

        if not user:
            return None, unauthorized()

        project = get_object_or_404(
            accessible_projects(user),
            id=project_id,
        )

        return user, project

    def get(self, request, project_id):
        user, project = self._project(
            request,
            project_id,
        )

        if user is None:
            return project

        return Response(
            project_detail(
                project,
                can_edit=can_edit(user, project),
                can_delete=can_manage(user, project),
            )
        )

    def patch(self, request, project_id):
        user, project = self._project(
            request,
            project_id,
        )

        if user is None:
            return project

        if not can_edit(user, project):
            return _forbidden(
                "Only team leads, the project lead, "
                "or the project creator can edit this project."
            )

        serializer = ProjectWriteSerializer(
            project,
            data=request.data,
            partial=True,
            team=project.team,
        )

        if not serializer.is_valid():
            return _bad(serializer.errors)

        project = serializer.save_project(
            user=user,
        )

        return Response(
            project_detail(
                project,
                can_edit=True,
                can_delete=can_manage(user, project),
            )
        )

    def delete(self, request, project_id):
        user, project = self._project(
            request,
            project_id,
        )

        if user is None:
            return project

        if not can_manage(user, project):
            return _forbidden(
                "Only team leads can delete projects."
            )

        project.delete()

        return Response(
            status=status.HTTP_204_NO_CONTENT,
        )


class _ChildView(_WriteView):
    """
    Shared plumbing for goals and milestones.
    """

    model = None
    serializer_class = None
    related_name = None
    limit = 0
    render = None

    def _parent(self, request, project_id):
        user = authenticate(request)

        if not user:
            return None, unauthorized()

        project = get_object_or_404(
            accessible_projects(user),
            id=project_id,
        )

        if not can_edit(user, project):
            return None, _forbidden(
                "Only team leads, the project lead, "
                "or the project creator can change this project."
            )

        return user, project

    def post(self, request, project_id):
        user, project = self._parent(
            request,
            project_id,
        )

        if user is None:
            return project

        manager = getattr(
            project,
            self.related_name,
        )

        if manager.count() >= self.limit:
            return _bad({
                "detail": (
                    f"A project can have at most "
                    f"{self.limit} of these."
                )
            })

        serializer = self.serializer_class(
            data=request.data,
        )

        if not serializer.is_valid():
            return _bad(serializer.errors)

        position = (
            manager.order_by("-position")
            .values_list("position", flat=True)
            .first()
            or 0
        ) + 1

        item = self.model.objects.create(
            project=project,
            created_by=user,
            position=position,
            **serializer.validated_data,
        )

        return Response(
            type(self).render(item),
            status=status.HTTP_201_CREATED,
        )

    def patch(self, request, project_id, item_id):
        user, project = self._parent(
            request,
            project_id,
        )

        if user is None:
            return project

        item = get_object_or_404(
            self.model,
            id=item_id,
            project=project,
        )

        serializer = self.serializer_class(
            data=request.data,
            partial=True,
        )

        if not serializer.is_valid():
            return _bad(serializer.errors)

        for field, value in serializer.validated_data.items():
            setattr(item, field, value)

        item.save()

        return Response(
            type(self).render(item),
        )

    def delete(self, request, project_id, item_id):
        user, project = self._parent(
            request,
            project_id,
        )

        if user is None:
            return project

        get_object_or_404(
            self.model,
            id=item_id,
            project=project,
        ).delete()

        return Response(
            status=status.HTTP_204_NO_CONTENT,
        )


class ProjectGoalView(_ChildView):
    model = ProjectGoal
    serializer_class = GoalWriteSerializer
    related_name = "goals"
    limit = MAX_GOALS
    render = staticmethod(goal_data)


class ProjectMilestoneView(_ChildView):
    model = ProjectMilestone
    serializer_class = MilestoneWriteSerializer
    related_name = "milestones"
    limit = MAX_MILESTONES
    render = staticmethod(milestone_data)
