from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "SafariJet Administration"
admin.site.site_title = "SafariJet Admin"
admin.site.index_title = "Airline operations"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
    path("accounts/", include("accounts.urls")),
    path("bookings/", include("bookings.urls")),
    path("payments/", include("payments.urls")),
    path("", include("flights.urls")),
]

handler404 = "flights.views.page_not_found"
