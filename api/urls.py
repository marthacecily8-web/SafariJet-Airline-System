from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("airports", views.AirportViewSet, basename="airport")
router.register("flights", views.FlightViewSet, basename="flight")
router.register("bookings", views.BookingViewSet, basename="booking")

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view(), name="api-register"),
    path("auth/token/", obtain_auth_token, name="api-token"),
    path("payments/mpesa/stk-push/", views.StkPushView.as_view(), name="api-stk-push"),
    path("payments/mpesa/callback/<str:secret>/", views.MpesaCallbackView.as_view(), name="api-mpesa-callback"),
    path("payments/<int:pk>/status/", views.PaymentStatusView.as_view(), name="api-payment-status"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
] + router.urls
