"""
Kimai maintenance.

    python manage.py kimai_sync --check      # settings + connection test
    python manage.py kimai_sync --backfill   # queue every entry not yet in Kimai
    python manage.py kimai_sync              # sync due entries now (no Celery needed)
"""

from django.core.management.base import BaseCommand, CommandError

from time_tracking.kimai import sync
from time_tracking.kimai.client import KimaiClient, KimaiError, kimai_enabled
from time_tracking.models import TimeEntry, TimeSegment


class Command(BaseCommand):
    help = "Check the Kimai connection, backfill old entries, or run pending syncs."

    def add_arguments(self, parser):
        parser.add_argument("--check", action="store_true", help="Test the Kimai connection.")
        parser.add_argument("--backfill", action="store_true", help="Queue entries that were never synced.")

    def handle(self, *args, check=False, backfill=False, **options):
        if not kimai_enabled():
            raise CommandError("Kimai is off: set KIMAI_URL and KIMAI_API_TOKEN (https, or KIMAI_ALLOW_HTTP).")

        if check:
            try:
                info = KimaiClient().ping()
            except KimaiError as exc:
                raise CommandError(f"Kimai is not reachable: {exc}") from None
            self.stdout.write(self.style.SUCCESS(f"Kimai reachable (version {info.get('version', '?')})."))
            self.stdout.write(str(sync.sync_status()))
            return

        if backfill:
            synced_entries = TimeSegment.objects.exclude(kimai_id=None).values("entry_id")
            count = (
                TimeEntry.objects.exclude(pk__in=synced_entries)
                .update(kimai_pending=True, kimai_attempts=0, kimai_error="", kimai_next_attempt_at=None)
            )
            self.stdout.write(f"Queued {count} entries.")

        done = 0
        for entry_id in sync.due_entry_ids(limit=10_000):
            if sync.sync_entry(entry_id) == "synced":
                done += 1
        deleted = sync.process_tombstones()
        self.stdout.write(self.style.SUCCESS(f"Synced {done} entries, deleted {deleted} Kimai timesheets."))
        self.stdout.write(str(sync.sync_status()))
