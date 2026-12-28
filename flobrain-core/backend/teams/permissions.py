"""Who may create teams and whom a lead may add.

Leading a team widens what a user can see (the people directory, intern
hours and scorecards), so the lead role must not be self-issued: only admins
and holders of the global ``team_lead`` role (granted by an admin in the
Django admin, Users > User roles) can create teams. See security report
finding 5.
"""

TEAM_CREATOR_ROLES = ("admin", "team_lead")


def can_create_teams(user) -> bool:
    return user.roles.filter(name__in=TEAM_CREATOR_ROLES).exists()
