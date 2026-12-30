
from django import forms
from django.contrib import admin, messages

from users.models import User

from . import services
from .models import (
    FloCashTransaction,
    MerchItem,
    Redemption,
    Recognition,
)


class FloCashTransactionForm(forms.ModelForm):
    def clean(self):
        cleaned = super().clean()
        user, amount = cleaned.get("user"), cleaned.get("amount")
        if user and amount is not None and amount < 0:
            # The admin saves inside a transaction, so this lock is held until
            # the row is stored and a redemption can't spend the same balance.
            User.objects.select_for_update().get(pk=user.pk)
            balance = services.get_flo_cash_balance(user)
            if balance + amount < 0:
                self.add_error(
                    "amount",
                    f"This would make the balance negative. {user} has {balance} Flo Cash.",
                )
        return cleaned


@admin.register(FloCashTransaction)
class FloCashTransactionAdmin(admin.ModelAdmin):
    """The ledger is append-only: correct a mistake by adding an adjustment."""

    form = FloCashTransactionForm
    fields = ("user", "amount", "type", "reason", "recognition", "created_at")
    readonly_fields = ("recognition", "created_at")
    list_display = ("user", "amount", "type", "reason", "created_at")
    list_filter = ("type", "created_at")
    search_fields = ("user__email", "reason")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        # Django also asks this when a user is deleted together with their
        # ledger. That stays possible; only the ledger's own pages refuse.
        page = request.resolver_match.url_name if request.resolver_match else ""
        if page.startswith("rewards_flocashtransaction"):
            return False
        return super().has_delete_permission(request, obj)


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
    # What was paid is what a rejection refunds, so it can't be edited, and the
    # status only changes through the actions below.
    readonly_fields = (
        "id", "user", "item", "price_paid", "status", "created_at", "updated_at"
    )
    actions = ("approve_selected", "fulfil_selected", "reject_selected")

    def has_add_permission(self, request):
        # Only redeeming charges the member; a row added here would be free.
        return False

    def _move(self, request, queryset, status, done_text):
        ids = list(queryset.values_list("pk", flat=True))
        done = sum(services.move_redemption(pk, status) for pk in ids)
        self.message_user(request, f"{done} redemption(s) {done_text}.")
        if done < len(ids):
            self.message_user(
                request,
                f"{len(ids) - done} skipped: already at or past that step.",
                messages.WARNING,
            )

    @admin.action(description="Approve selected redemptions", permissions=["change"])
    def approve_selected(self, request, queryset):
        self._move(request, queryset, Redemption.STATUS_APPROVED, "approved")

    @admin.action(
        description="Mark selected redemptions as fulfilled", permissions=["change"]
    )
    def fulfil_selected(self, request, queryset):
        self._move(request, queryset, Redemption.STATUS_FULFILLED, "marked as fulfilled")

    @admin.action(
        description="Reject selected redemptions and refund them", permissions=["change"]
    )
    def reject_selected(self, request, queryset):
        self._move(request, queryset, Redemption.STATUS_REJECTED, "rejected and refunded")


@admin.register(Recognition)
class RecognitionAdmin(admin.ModelAdmin):
    list_display = (
        "nominator", "nominee", "category", "title", "status", "created_at"
    )
    list_filter = ("status", "category", "created_at")
    search_fields = (
        "nominator__email", "nominee__email", "title", "message"
    )
    # Status only changes through the actions below, so approving always
    # notifies the nominee and pays the nominator exactly once.
    readonly_fields = ("id", "status", "reviewed_by", "reviewed_at", "created_at")
    actions = ("approve_selected", "reject_selected")

    @admin.action(
        description="Approve selected pending recognitions",
        permissions=["change"],
    )
    def approve_selected(self, request, queryset):
        done = sum(services.approve(pk) for pk in queryset.values_list("pk", flat=True))
        self.message_user(request, f"{done} recognition(s) approved.")

    @admin.action(
        description="Reject selected pending recognitions",
        permissions=["change"],
    )
    def reject_selected(self, request, queryset):
        done = sum(services.reject(pk) for pk in queryset.values_list("pk", flat=True))
        self.message_user(request, f"{done} recognition(s) rejected.")
