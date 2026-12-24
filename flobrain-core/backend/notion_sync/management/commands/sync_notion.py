from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from notion_sync.client import NotionError
from notion_sync.sync import SyncAlreadyRunning, run_sync


class Command(BaseCommand):
    help = "Mirror Notion Teams, Team Members, Tasks and Masterclasses into FloBrain."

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
        masterclasses_configured = bool(
            getattr(settings, "NOTION_MASTERCLASSES_DATA_SOURCE_ID", "")
        )
        for source, count in counts.items():
            if source == "masterclasses" and not masterclasses_configured:
                # 0 here means "not attempted", not "Notion returned nothing".
                self.stdout.write(
                    "masterclasses: skipped (NOTION_MASTERCLASSES_DATA_SOURCE_ID not set)"
                )
                continue
            self.stdout.write(f"{source}: {count} pages synced")
