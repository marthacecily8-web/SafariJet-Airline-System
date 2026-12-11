from django.contrib import admin

from .models import Booking, Passenger


class PassengerInline(admin.TabularInline):
    model = Passenger
    extra = 0


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("reference", "user", "flight", "cabin", "status", "total_amount", "created_at")
    list_filter = ("status", "cabin")
    search_fields = ("reference", "user__username", "user__email", "contact_phone")
    inlines = [PassengerInline]
    readonly_fields = ("reference", "created_at", "updated_at")
