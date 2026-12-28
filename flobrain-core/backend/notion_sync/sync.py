"""
Mirror Notion Teams, Team Members, Tasks and Masterclasses into the local
notion_* tables.

Incremental runs ask Notion only for pages edited since the last high-water
mark (minus a small overlap). A full run re-reads everything and deletes
mirror rows Notion no longer returns (deleted, trashed or moved pages).
Masterclasses are the exception: they are archived, never deleted, because
user progress (masterclasses.MasterclassAssignment) points at them.

Order matters: teams, then members (so task "Team Members" relations can be
resolved to emails), then tasks. Masterclasses run last; they only need
Notion team IDs, which are plain strings and need no other source first.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from users.models import User

from . import parsing
from .client import NotionClient, NotionError, is_configured
from .models import (
    NotionMasterclass,
    NotionMasterclassTeam,
    NotionMember,
    NotionMemberTeam,
    NotionSyncState,
    NotionTask,
    NotionTaskPerson,
    NotionTaskTeam,
    NotionTeam,
)

logger = logging.getLogger(__name__)

LOCK_KEY = "notion_sync:lock"
LOCK_SECONDS = 30 * 60
OVERLAP = timedelta(minutes=2)

SOURCE_TEAMS = "teams"
SOURCE_MEMBERS = "members"
SOURCE_TASKS = "tasks"
SOURCE_MASTERCLASSES = "masterclasses"

# Accepted names of the Masterclasses -> Teams relation, in priority order.
MASTERCLASS_TEAM_PROPERTIES = ("Teams", "Team")


class SyncAlreadyRunning(Exception):
    pass


def run_sync(*, full=False, client=None):
    """Sync every configured data source. Returns {source: rows_upserted}.

    Raises SyncAlreadyRunning if another sync holds the lock, NotionError on
    API failures (the failing source's state records the error).

    Masterclasses are skipped (count 0) until
    NOTION_MASTERCLASSES_DATA_SOURCE_ID is configured.
    """
    if client is None and not is_configured():
        raise NotionError("NOTION_API_TOKEN is not set.")

    if not cache.add(LOCK_KEY, "1", LOCK_SECONDS):
        raise SyncAlreadyRunning()

    try:
        client = client or NotionClient()

        results = {
            SOURCE_TEAMS: _sync_source(
                SOURCE_TEAMS,
                settings.NOTION_TEAMS_DATA_SOURCE_ID,
                _upsert_team,
                NotionTeam,
                client,
                full,
            ),
            SOURCE_MEMBERS: _sync_source(
                SOURCE_MEMBERS,
                settings.NOTION_MEMBERS_DATA_SOURCE_ID,
                _upsert_member,
                NotionMember,
                client,
                full,
            ),
            SOURCE_TASKS: _sync_source(
                SOURCE_TASKS,
                settings.NOTION_TASKS_DATA_SOURCE_ID,
                _upsert_task,
                NotionTask,
                client,
                full,
            ),
        }

        masterclass_data_source_id = getattr(
            settings,
            "NOTION_MASTERCLASSES_DATA_SOURCE_ID",
            "",
        )

        if masterclass_data_source_id:
            results[SOURCE_MASTERCLASSES] = _sync_source(
                SOURCE_MASTERCLASSES,
                masterclass_data_source_id,
                _upsert_masterclass,
                NotionMasterclass,
                client,
                full,
            )
        else:
            results[SOURCE_MASTERCLASSES] = 0
            # INFO, not WARNING: this runs every few minutes and is an
            # expected state until the environment sets the ID.
            logger.info(
                "Skipping Masterclasses sync: "
                "NOTION_MASTERCLASSES_DATA_SOURCE_ID is not configured."
            )

        return results

    finally:
        cache.delete(LOCK_KEY)


def _sync_source(source, data_source_id, upsert, model, client, full):
    state, _ = NotionSyncState.objects.get_or_create(source=source)

    started = timezone.now()
    state.last_started_at = started
    state.save(update_fields=["last_started_at"])

    incremental = not full and state.high_watermark is not None
    edited_since = (
        state.high_watermark - OVERLAP
        if incremental
        else None
    )

    seen = set()
    watermark = state.high_watermark
    count = 0

    try:
        for page in client.query_data_source(
            data_source_id,
            edited_since=edited_since,
        ):
            page_id = page.get("id")

            if (
                not isinstance(page_id, str)
                or not parsing._looks_like_id(page_id)
            ):
                continue

            if page.get("in_trash") or page.get("archived"):
                _remove_rows(
                    model,
                    model.objects.filter(pk=parsing.normalize_id(page_id)),
                )
                continue

            with transaction.atomic():
                notion_id = upsert(page)

            seen.add(notion_id)
            count += 1

            edited = parsing.page_timestamp(
                page,
                "last_edited_time",
            )

            if edited and (
                watermark is None or edited > watermark
            ):
                watermark = edited

    except NotionError as exc:
        state.last_error = str(exc)[:1000]
        state.save(update_fields=["last_error"])

        logger.warning(
            "Notion sync of %s failed: %s",
            source,
            exc,
        )
        raise

    if not incremental:
        # Full sync: remove mirror rows no longer returned by Notion.
        _remove_rows(model, model.objects.exclude(pk__in=seen))
        state.last_full_sync_at = timezone.now()

    state.high_watermark = watermark
    state.last_success_at = timezone.now()
    state.last_error = ""
    state.last_count = count
    state.save()

    if source == SOURCE_MEMBERS:
        link_members_to_users()

    return count


def _remove_rows(model, queryset):
    """Drop mirror rows Notion no longer has.

    Masterclasses are only flagged ``archived``: assignments (with user
    progress) reference them with on_delete=PROTECT, and a page that is
    briefly unshared or a misconfigured data source ID must not wipe
    everyone's progress. The upsert clears the flag if the page returns.
    """
    if model is NotionMasterclass:
        queryset.filter(archived=False).update(archived=True)
    else:
        queryset.delete()


def _upsert_team(page):
    notion_id = parsing.normalize_id(page["id"])

    NotionTeam.objects.update_or_create(
        notion_id=notion_id,
        defaults={
            "name": parsing.title_of(page, limit=255),
            "status": parsing.text_value(
                page,
                "Status",
                limit=50,
            ),
            "masterclass_count": len(
                parsing.relation_ids(page, "MasterClasses")
            ),
            "url": parsing.page_url(page),
            "last_edited_time": parsing.page_timestamp(
                page,
                "last_edited_time",
            ),
        },
    )

    return notion_id


def _upsert_member(page):
    notion_id = parsing.normalize_id(page["id"])

    member, _ = NotionMember.objects.update_or_create(
        notion_id=notion_id,
        defaults={
            "name": parsing.title_of(page, limit=255),
            "email": parsing.text_value(page, "Email"),
            "personal_email": parsing.text_value(
                page,
                "Personal Email",
            ),
            "role": parsing.text_value(
                page,
                "Role",
                limit=50,
            ),
            "status": parsing.text_value(
                page,
                "Status",
                limit=50,
            ),
            "time_commitment": parsing.number_value(
                page,
                "Time Commitment",
            ),
            "total_seconds": parsing.number_value(
                page,
                "Total s",
            ),
            "url": parsing.page_url(page),
            "last_edited_time": parsing.page_timestamp(
                page,
                "last_edited_time",
            ),
        },
    )

    team_ids = set(
        parsing.relation_ids(page, "Team")
    )

    member.team_links.exclude(
        team_notion_id__in=team_ids
    ).delete()

    existing = set(
        member.team_links.values_list(
            "team_notion_id",
            flat=True,
        )
    )

    NotionMemberTeam.objects.bulk_create([
        NotionMemberTeam(
            member=member,
            team_notion_id=team_id,
        )
        for team_id in team_ids - existing
    ])

    return notion_id


def _upsert_task(page):
    notion_id = parsing.normalize_id(page["id"])

    due_start, due_end = parsing.date_range(
        page,
        "Calendar duration",
    )

    task, _ = NotionTask.objects.update_or_create(
        notion_id=notion_id,
        defaults={
            "title": parsing.title_of(page),
            "status": parsing.text_value(
                page,
                "Status",
                limit=50,
            ),
            "priority": parsing.text_value(
                page,
                "Priority",
                limit=50,
            ),
            "description": parsing.text_value(
                page,
                "Description",
                limit=2000,
            ),
            "due_start": due_start,
            "due_end": due_end,
            "done_at": parsing.datetime_value(
                page,
                "Done at",
            ),
            "blocked_by_count": len(
                parsing.relation_ids(page, "Blocked by")
            ),
            "url": parsing.page_url(page),
            "created_time": parsing.page_timestamp(
                page,
                "created_time",
            ),
            "last_edited_time": parsing.page_timestamp(
                page,
                "last_edited_time",
            ),
        },
    )

    team_ids = set(
        parsing.relation_ids(page, "Team")
    )

    task.team_links.all().delete()

    NotionTaskTeam.objects.bulk_create([
        NotionTaskTeam(
            task=task,
            team_notion_id=team_id,
        )
        for team_id in team_ids
    ])

    people = set()

    for email in parsing.people_emails(page, "Assignees"):
        people.add(
            (email, NotionTaskPerson.RELATION_ASSIGNEE)
        )

    for email in parsing.people_emails(page, "Owner"):
        people.add(
            (email, NotionTaskPerson.RELATION_OWNER)
        )

    member_ids = parsing.relation_ids(
        page,
        "Team Members",
    )

    if member_ids:
        for member in NotionMember.objects.filter(
            notion_id__in=member_ids
        ):
            for email in {
                member.email,
                member.personal_email,
            } - {""}:
                people.add(
                    (email, NotionTaskPerson.RELATION_MEMBER)
                )

    task.people.all().delete()

    NotionTaskPerson.objects.bulk_create([
        NotionTaskPerson(
            task=task,
            email=email,
            relation=relation,
        )
        for email, relation in people
    ])

    return notion_id


def _upsert_masterclass(page):
    """
    Mirror a Masterclass page and its linked Teams.

    The team relation is read from a property named "Teams" or "Team"
    (matched case-insensitively): the Tasks and Members databases call it
    "Team", and the name on the Masterclasses side is not guaranteed.
    """
    notion_id = parsing.normalize_id(page["id"])

    masterclass, _ = NotionMasterclass.objects.update_or_create(
        notion_id=notion_id,
        defaults={
            "name": parsing.title_of(page, limit=500),
            "url": parsing.page_url(page),
            "archived": False,
            "last_edited_time": parsing.page_timestamp(
                page,
                "last_edited_time",
            ),
        },
    )

    if parsing.prop(page, *MASTERCLASS_TEAM_PROPERTIES) is None:
        # Without team links non-admins see nothing, so surface a schema
        # mismatch in the logs (IDs only, never page content).
        logger.warning(
            "Masterclass page %s has no Teams/Team relation property.",
            notion_id,
        )

    team_ids = set(
        parsing.relation_ids(page, *MASTERCLASS_TEAM_PROPERTIES)
    )

    # Remove links that no longer exist in Notion.
    masterclass.team_links.exclude(
        team_notion_id__in=team_ids
    ).delete()

    existing = set(
        masterclass.team_links.values_list(
            "team_notion_id",
            flat=True,
        )
    )

    # Add newly linked teams.
    NotionMasterclassTeam.objects.bulk_create([
        NotionMasterclassTeam(
            masterclass=masterclass,
            team_notion_id=team_id,
        )
        for team_id in team_ids - existing
    ])

    return notion_id


def link_members_to_users():
    """Point NotionMember.user at the FloBrain user with the same email."""
    emails = set()

    for member in NotionMember.objects.all().only(
        "email",
        "personal_email",
    ):
        emails.update({
            member.email,
            member.personal_email,
        } - {""})

    # Only accounts that proved they own the address (email confirmation link):
    # otherwise anyone could register a member's email and inherit their data.
    by_email = {
        email: user_id
        for user_id, email in (
            User.objects.filter(email_verified_at__isnull=False)
            .annotate(e=Lower("email"))
            .filter(e__in=emails)
            .values_list("id", "e")
        )
    }

    for member in NotionMember.objects.all():
        user_id = (
            by_email.get(member.email)
            or by_email.get(member.personal_email)
        )

        if member.user_id != user_id:
            member.user_id = user_id
            member.save(update_fields=["user"])


def emails_for_user(user):
    """Every email FloBrain should treat as ``user`` in Notion data.

    Empty until the user confirms their address, for the same reason as
    ``link_members_to_users``.
    """
    if getattr(user, "email_verified_at", None) is None:
        return set()
    emails = (
        {user.email.strip().lower()}
        if user.email
        else set()
    )

    for member in NotionMember.objects.filter(
        Q(user=user)
        | Q(email=user.email.lower())
        | Q(personal_email=user.email.lower())
    ):
        emails.update({
            member.email,
            member.personal_email,
        } - {""})

    return emails