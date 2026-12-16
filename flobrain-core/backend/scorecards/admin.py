from django.contrib import admin

from .models import Scorecard


@admin.register(Scorecard)
class ScorecardAdmin(admin.ModelAdmin):
    list_display = ("intern", "team", "week_start", "status", "overall_score", "reviewer")
    list_filter = ("status", "team")
    raw_id_fields = ("intern", "team", "reviewer")
