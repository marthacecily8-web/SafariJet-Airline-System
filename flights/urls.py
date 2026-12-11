from django.urls import path

from . import views

app_name = "flights"

urlpatterns = [
    path("", views.home, name="home"),
    path("flights/", views.flight_search, name="search"),
    path("flights/<int:pk>/", views.flight_detail, name="detail"),
]
