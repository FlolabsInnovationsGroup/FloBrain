from django.core.management.base import BaseCommand, CommandError

from notion_sync.client import NotionError
from notion_sync.sync import SyncAlreadyRunning, run_sync


class Command(BaseCommand):
    help = "Mirror Notion Teams, Team Members and Tasks into FloBrain."

    def add_arguments(self, parser):
        parser.add_argument(
            "--full",
            action="store_true",
            help="Re-read everything and remove rows deleted in Notion.",
        )

    def handle(self, *args, **options):
        try:
            counts = run_sync(full=options["full"])
        except SyncAlreadyRunning:
            raise CommandError("Another Notion sync is already running.")
        except NotionError as exc:
            raise CommandError(str(exc))
        for source, count in counts.items():
            self.stdout.write(f"{source}: {count} pages synced")
