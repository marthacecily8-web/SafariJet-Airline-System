from django.contrib import admin

from .models import Airport, Flight


@admin.register(Airport)
class AirportAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "city", "country")
    search_fields = ("code", "name", "city")


@admin.register(Flight)
class FlightAdmin(admin.ModelAdmin):
    list_display = ("flight_number", "origin", "destination", "departure_time", "economy_price", "seats_available", "status")
    list_filter = ("status", "origin", "destination")
    search_fields = ("flight_number",)
    date_hierarchy = "departure_time"
    list_editable = ("status",)
