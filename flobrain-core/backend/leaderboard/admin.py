from django.contrib import admin

from .models import Badge, Challenge, PointLedger, UserBadge, UserChallenge


@admin.register(PointLedger)
class PointLedgerAdmin(admin.ModelAdmin):
    """The ledger is append-only: correct a mistake with a manual adjustment."""

    list_display = ("user", "points", "source", "reason", "source_key", "created_at")
    list_filter = ("source", "created_at")
    search_fields = ("user__email", "user__username", "reason", "source_key")
    readonly_fields = (
        "id",
        "user",
        "points",
        "reason",
        "source",
        "source_key",
        "awarded_by",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        page = request.resolver_match.url_name if request.resolver_match else ""
        if page.startswith("leaderboard_pointledger"):
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Badge)
class BadgeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "tier",
        "bonus_points",
        "goal_type",
        "goal_target",
        "starts_on",
        "ends_on",
        "active",
    )
    list_filter = ("tier", "goal_type", "active")
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "bonus_points",
        "goal_type",
        "goal_target",
        "starts_on",
        "ends_on",
        "active",
    )
    list_filter = ("goal_type", "active")
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(UserBadge)
class UserBadgeAdmin(admin.ModelAdmin):
    list_display = ("user", "badge", "earned_at")
    search_fields = ("user__email", "badge__name")
    readonly_fields = ("id", "user", "badge", "earned_at")

    def has_add_permission(self, request):
        return False


@admin.register(UserChallenge)
class UserChallengeAdmin(admin.ModelAdmin):
    list_display = ("user", "challenge", "completed_at")
    search_fields = ("user__email", "challenge__name")
    readonly_fields = ("id", "user", "challenge", "completed_at")

    def has_add_permission(self, request):
        return False
