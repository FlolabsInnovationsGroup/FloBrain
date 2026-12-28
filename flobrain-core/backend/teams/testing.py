"""Test helpers for team permissions."""
from users.models import Role, UserRole


def grant_team_lead(user):
    """Give ``user`` the global team_lead role (may create teams, sees the directory)."""
    role, _ = Role.objects.get_or_create(name="team_lead")
    UserRole.objects.get_or_create(user=user, role=role)
    return user
