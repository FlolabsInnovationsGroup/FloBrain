from django.contrib import admin

from .models import (
    CanonicalMemory,
    ImportJob,
    MemoryCandidate,
    MemoryCategory,
    MemoryEvent,
    MemorySpace,
    ProcessingPolicy,
    RetrievalLog,
    SourceEvidence,
)


class ReadOnlyAdmin(admin.ModelAdmin):
    """Shows only the listed columns and changes nothing.

    Staff see ids, states and times. Memory text (subject, predicate, value,
    tags, category names, quotes, submitted input) is left out on purpose, and every write goes
    through ``services/domain.py``.
    """

    def get_fields(self, request, obj=None):
        return self.list_display

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MemorySpace)
class MemorySpaceAdmin(ReadOnlyAdmin):
    list_display = ("id", "kind", "owner_user_id", "owner_team_id", "default_sensitivity", "created_at")
    list_filter = ("kind",)


@admin.register(MemoryCategory)
class MemoryCategoryAdmin(ReadOnlyAdmin):
    list_display = ("id", "space_id", "created_by_id", "created_at")


@admin.register(ProcessingPolicy)
class ProcessingPolicyAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "name", "space_id", "require_review", "allow_external_extraction",
        "retain_raw_archive", "default_sensitivity", "updated_at",
    )


@admin.register(ImportJob)
class ImportJobAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "space_id", "method", "source_provider", "state", "attempt", "counts",
        "created_at", "finished_at",
    )
    list_filter = ("state", "method")


@admin.register(CanonicalMemory)
class CanonicalMemoryAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "space_id", "kind", "status", "sensitivity", "data_class", "verification_status",
        "version", "created_at", "updated_at",
    )
    list_filter = ("status", "kind", "sensitivity", "data_class")


@admin.register(SourceEvidence)
class SourceEvidenceAdmin(ReadOnlyAdmin):
    list_display = ("id", "memory_id", "import_job_id", "provider", "retention_state", "created_at")


@admin.register(MemoryCandidate)
class MemoryCandidateAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "space_id", "import_job_id", "kind", "claim_type", "status", "confidence",
        "committed_memory_id", "reviewed_at", "created_at",
    )
    list_filter = ("status", "claim_type")


@admin.register(MemoryEvent)
class MemoryEventAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "space_id", "event_type", "actor_id", "memory_id", "candidate_id", "import_job_id",
        "request_id", "created_at",
    )
    list_filter = ("event_type",)


# The rt_* chunk tables hold copies of private text, so they are not registered.
@admin.register(RetrievalLog)
class RetrievalLogAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "request_id", "reader", "user_id", "buddy_id", "counts", "timings", "disclosure_id", "created_at",
    )
    list_filter = ("reader",)
