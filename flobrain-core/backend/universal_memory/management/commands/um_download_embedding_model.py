from django.core.management.base import BaseCommand, CommandError
from requests import RequestException

from universal_memory.retrieval.embeddings import EmbeddingError, download_model


class Command(BaseCommand):
    help = "Download and verify the embedding model (once per machine or image build)."

    def handle(self, *args, **options):
        try:
            self.stdout.write(f"Embedding model ready in {download_model()}")
        except (EmbeddingError, RequestException, OSError) as error:
            raise CommandError(f"Could not install the embedding model: {error}") from error
