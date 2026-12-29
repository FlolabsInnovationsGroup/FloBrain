
from django.contrib import admin

from .models import (
    FloCashTransaction,
    MerchItem,
    Redemption,
    Recognition,
)


@admin.register(FloCashTransaction)
class FloCashTransactionAdmin(admin.ModelAdmin):
    list_display = ("user", "amount", "type", "reason", "created_at")
    list_filter = ("type", "created_at")
    search_fields = ("user__email", "reason")
    readonly_fields = ("id", "created_at")


@admin.register(MerchItem)
class MerchItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "stock", "active")
    list_filter = ("category", "active")
    search_fields = ("name", "category")


@admin.register(Redemption)
class RedemptionAdmin(admin.ModelAdmin):
    list_display = ("user", "item", "price_paid", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("user__email", "item__name")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Recognition)
class RecognitionAdmin(admin.ModelAdmin):
    list_display = (
        "nominator", "nominee", "category", "status", "created_at"
    )
    list_filter = ("category", "status", "created_at")
    search_fields = (
        "nominator__email", "nominee__email", "title", "message"
    )
    readonly_fields = ("id", "created_at")
