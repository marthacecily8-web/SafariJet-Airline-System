from django.urls import path

from . import views

app_name = "bookings"

urlpatterns = [
    path("", views.my_bookings, name="my_bookings"),
    path("book/<int:flight_id>/", views.book_flight, name="book"),
    path("<str:reference>/", views.booking_detail, name="detail"),
    path("<str:reference>/ticket/", views.ticket, name="ticket"),
    path("<str:reference>/cancel/", views.cancel, name="cancel"),
]
