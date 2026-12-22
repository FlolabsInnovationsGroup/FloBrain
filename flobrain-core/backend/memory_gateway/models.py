import hashlib
import secrets
import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone

TOKEN_SCHEME = "fbm_"
TOKEN_PREFIX_CHARS = 12
MAX_ACTIVE_TOKENS = 25


def generate_token() -> str:
    return TOKEN_SCHEME + secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """The token is 256 random bits, so a plain SHA-256 is enough (no salt or slow hash)."""
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def password_mark(user) -> str:
    """Changes when the user's password does. A hash of the stored (salted) password hash."""
    return hashlib.sha256(user.password_hash.encode("utf-8", "replace")).hexdigest()


class MemoryAccessTokenQuerySet(models.QuerySet):
    def active(self):
        """Neither revoked nor expired. The password mark is not checked here."""
        return self.filter(revoked_at__isnull=True).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
        )

    def usable_by(self, user):
        """The user's active tokens that were made with the current password."""
        return self.active().filter(user=user, password_mark=password_mark(user))


class MemoryAccessToken(models.Model):
    """A revocable credential that lets one assistant connection reach one user's memory.

    Only the hash is stored; the plain token is shown once, when it is created.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        "users.User", on_delete=models.CASCADE, related_name="memory_access_tokens"
    )
    label = models.CharField(max_length=100)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    token_prefix = models.CharField(max_length=TOKEN_PREFIX_CHARS, editable=False)
    # A token stops working when the password changes, so that someone who got into the
    # account can't keep reading its memories. Compared on every use; see password_mark().
    password_mark = models.CharField(max_length=64, editable=False)
    can_write = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    last_used_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    objects = MemoryAccessTokenQuerySet.as_manager()

    class Meta:
        db_table = "memory_access_tokens"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "revoked_at"], name="memory_token_user_revoked")]

    def __str__(self):
        return f"{self.token_prefix}..."


class MemoryImportLock(models.Model):
    """One row per user. Updating it inside a transaction makes that user's imports take turns.

    memory_nodes has no unique rule on content, so this is what stops two identical
    imports arriving together from both saving. It is an UPDATE, not SELECT FOR UPDATE,
    so that it also works on SQLite, and the database releases it if a worker dies.
    """

    user = models.OneToOneField(
        "users.User", on_delete=models.CASCADE, primary_key=True, related_name="+"
    )
    touched_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "memory_import_locks"
