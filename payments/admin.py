from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "phone", "amount", "status", "mpesa_receipt", "created_at")
    list_filter = ("status",)
    search_fields = ("booking__reference", "phone", "mpesa_receipt", "checkout_request_id")
    readonly_fields = ("created_at", "updated_at")
