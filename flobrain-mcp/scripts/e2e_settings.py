"""Django settings for scripts/e2e_live.py: the backend's own settings on a throwaway database.

Refuses to load unless E2E_DIR is a folder that e2e_live.py made.
"""

import os
from pathlib import Path

import dotenv
from django.core.exceptions import ImproperlyConfigured

DIR_PREFIX = "flobrain-e2e-"

_dir = Path(os.environ.get("E2E_DIR") or ".").resolve()
if not _dir.name.startswith(DIR_PREFIX) or not _dir.is_dir():
    raise ImproperlyConfigured("E2E_DIR must be the temporary folder made by e2e_live.py")

# A developer's .env must not reach this run: it can name real services and keys.
dotenv.load_dotenv = lambda *args, **kwargs: False

from flobrain.settings import *  # noqa: E402, F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": _dir / "backend.sqlite3",
        "OPTIONS": {"timeout": 30},
    }
}
MEDIA_ROOT = _dir / "media"
MEMORY_VECTOR_DB_PATH = str(_dir / "vectors")
MEMORY_EMBEDDING_FUNCTION = "memory.testing.FakeEmbeddingFunction"  # Downloads no model.
