"""``core.access.resolve.Directory`` over FloBrain's users, teams and memory spaces.

Every answer is read from the database now; nothing is cached. Buddies, rooms and
website channels have no registry in FloBrain yet, so they answer "none" and the
library then refuses them (``AccessDenied`` / ``NotFound``).
"""
from __future__ import annotations

from collections.abc import Iterable
from uuid import UUID

from teams.models import Team, TeamMember
from universal_memory.core.access.resolve import BuddyGrant, OrgSpace
from universal_memory.models import MemorySpace
from users.models import User


class FloBrainDirectory:
    def personal_space(self, user_id: UUID) -> UUID | None:
        """Made on first use. None when the account no longer exists."""
        if not User.objects.filter(id=user_id).exists():
            return None
        space, _ = MemorySpace.objects.get_or_create(
            kind=MemorySpace.Kind.PERSONAL, owner_user_id=user_id
        )
        return space.id

    def org_space(self, org_id: int) -> OrgSpace | None:
        """Made on first use. None when the team does not exist."""
        if not Team.objects.filter(id=org_id).exists():
            return None
        space, _ = MemorySpace.objects.get_or_create(
            kind=MemorySpace.Kind.ORGANIZATION, owner_team_id=org_id
        )
        return OrgSpace(space.id, space.access_policy or {})

    def role(self, user_id: UUID, org_id: int) -> str | None:
        return (
            TeamMember.objects.filter(user_id=user_id, team_id=org_id)
            .values_list("role", flat=True)
            .first()
        )

    def team_ids(self, user_id: UUID) -> Iterable[int]:
        return TeamMember.objects.filter(user_id=user_id).values_list("team_id", flat=True)

    def buddy_grant(self, user_id: UUID, buddy_id: str) -> BuddyGrant | None:
        return None

    def room_org(self, room_id: int) -> int | None:
        return None

    def channel_folders(self, channel_id: str) -> Iterable[str] | None:
        return None
