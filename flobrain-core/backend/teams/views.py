import logging
import uuid

from django.shortcuts import render

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Q
from .models import Team, TeamMember
from .serializers import (
    TeamListSerializer,
    TeamDetailSerializer,
    TeamCreateSerializer,
    TeamAddMemberSerializer,
)
from flobrain.api_support import JWTUserRateThrottle
from users.views import get_user_from_request
from users.models import User
from notifications.services import notify

logger = logging.getLogger(__name__)
from flobrain.api_errors import bad_request, forbidden, not_found, unauthorized, validation_error
from .permissions import can_create_teams


class TeamListCreateView(APIView):
    throttle_classes = [JWTUserRateThrottle]
    throttle_scope = "v2_write"

    def get(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()
        # Teams where the user is a member OR the creator, without duplicates.
        teams = Team.objects.filter(
            Q(members__user=user) | Q(created_by=user)
        ).select_related("created_by").distinct()
        serializer = TeamListSerializer(teams, many=True)
        return Response(serializer.data)

    def post(self, request):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()

        # Creating a team makes the creator its lead, so it is not open to everyone.
        if not can_create_teams(user):
            return forbidden("Only admins and team leads approved by an admin can create teams.")

        serializer = TeamCreateSerializer(
            data=request.data,
            context={"request": request, "user": user}
        )

        if serializer.is_valid():
            team = serializer.save()
            return Response(
                TeamDetailSerializer(team).data,
                status=status.HTTP_201_CREATED
            )

        return validation_error(serializer.errors)



class TeamDetailView(APIView):

    def get(self, request, team_id):
        # Authenticate the user
        user = get_user_from_request(request)

        if not user:
            return unauthorized()

        # Check that the user belongs to the requested team
        team = Team.objects.filter(
            id=team_id,
            members__user=user
        ).select_related("created_by").distinct().first()

        # Return 404 if the team doesn't exist or user isn't a member
        if not team:
            return not_found("Team not found")

        # Serialize and return full team details
        serializer = TeamDetailSerializer(team)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )


class TeamMemberView(APIView):

    def post(self, request, team_id):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()

        team = Team.objects.filter(id=team_id).first()
        if not team:
            return not_found("Team not found")

        if not TeamMember.objects.filter(
            team=team, user=user, role="lead"
        ).exists():
            return forbidden("Only team leads can add members")

        # Reject an existing membership before creating another one.
        # Invalid UUIDs fall through to the serializer.
        requested_user_id = request.data.get("user_id") if hasattr(request.data, "get") else None
        if requested_user_id:
            try:
                parsed_user_id = uuid.UUID(str(requested_user_id))
            except (ValueError, TypeError, AttributeError):
                parsed_user_id = None

            if (
                parsed_user_id is not None
                and TeamMember.objects.filter(
                    team=team,
                    user_id=parsed_user_id,
                ).exists()
            ):
                return bad_request("User is already a member of this team")

        serializer = TeamAddMemberSerializer(
            data=request.data,
            context={"team": team, "user": user}
        )

        if serializer.is_valid():
            member = serializer.save()
            logger.info(
                "Team %s: user %s added user %s as %s",
                team.id, user.id, member.user_id, member.role,
            )
            notify(
                user=member.user,
                type="team_added",
                title="Added to a team",
                message=f'{user.username or user.email} added you to the team "{team.name}" as {member.role}.',
                link=f"/leadership/teams/{team.id}",
            )
            team = Team.objects.get(id=team.id)
            return Response(
                TeamDetailSerializer(team).data,
                status=status.HTTP_200_OK
            )

        non_field_errors = serializer.errors.get("non_field_errors", [])
        if any(
            "already a member of this team" in str(error)
            for error in non_field_errors
        ):
            return bad_request("User is already a member of this team")

        return validation_error(serializer.errors)

    def delete(self, request, team_id, user_id):
        user = get_user_from_request(request)
        if not user:
            return unauthorized()

        team = Team.objects.filter(id=team_id).first()
        if not team:
            return not_found("Team not found")

        if not TeamMember.objects.filter(
            team=team, user=user, role="lead"
        ).exists():
            return forbidden("Only team leads can remove members")

        if user_id == user.id:
            return bad_request("Team lead cannot remove themselves")

        member = TeamMember.objects.filter(team=team, user_id=user_id).first()
        if not member:
            return not_found("Member not found")

        member.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
