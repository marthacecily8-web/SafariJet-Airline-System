from datetime import date as date_cls

from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Booking
from bookings.services import BookingError, cancel_booking
from flights.models import Airport, Flight
from payments import services as payment_services
from payments.models import Payment

from . import serializers as s


# ------------------------------------------------------------------- auth
@extend_schema(tags=["Auth"], request=s.RegisterSerializer, responses={201: s.TokenResponseSerializer},
               summary="Create an account and get an API token")
class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        ser = s.RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "username": user.username}, status=status.HTTP_201_CREATED)


# --------------------------------------------------------------- airports
@extend_schema_view(
    list=extend_schema(tags=["Airports"], summary="List airports",
                       parameters=[OpenApiParameter("q", str, description="Search by code, city or name")]),
    retrieve=extend_schema(tags=["Airports"], summary="Get one airport"),
)
class AirportViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = s.AirportSerializer
    queryset = Airport.objects.all()
    pagination_class = None

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(Q(code__icontains=q) | Q(city__icontains=q) | Q(name__icontains=q))
        return qs


# ---------------------------------------------------------------- flights
@extend_schema_view(
    list=extend_schema(
        tags=["Flights"], summary="Search flights",
        parameters=[
            OpenApiParameter("origin", str, description="Origin IATA code, e.g. NBO"),
            OpenApiParameter("destination", str, description="Destination IATA code, e.g. MBA"),
            OpenApiParameter("date", OpenApiTypes.DATE, description="Departure date (YYYY-MM-DD)"),
            OpenApiParameter("passengers", int, description="Only flights with at least this many seats"),
            OpenApiParameter("ordering", str, enum=["departure_time", "economy_price", "-economy_price", "duration"],
                             description="Sort order"),
        ],
    ),
    retrieve=extend_schema(tags=["Flights"], summary="Get one flight"),
)
class FlightViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = s.FlightSerializer
    queryset = Flight.objects.select_related("origin", "destination")

    def get_queryset(self):
        qs = super().get_queryset().filter(departure_time__gt=timezone.now()).exclude(status="CANCELLED")
        p = self.request.query_params
        if p.get("origin"):
            qs = qs.filter(origin__code__iexact=p["origin"])
        if p.get("destination"):
            qs = qs.filter(destination__code__iexact=p["destination"])
        if p.get("date"):
            try:
                d = date_cls.fromisoformat(p["date"])
                qs = qs.filter(departure_time__date=d)
            except ValueError:
                qs = qs.none()
        if p.get("passengers", "").isdigit():
            qs = qs.filter(seats_available__gte=int(p["passengers"]))
        ordering = p.get("ordering", "departure_time")
        if ordering in {"departure_time", "economy_price", "-economy_price"}:
            qs = qs.order_by(ordering, "departure_time")
        return qs


# --------------------------------------------------------------- bookings
@extend_schema_view(
    list=extend_schema(tags=["Bookings"], summary="My bookings"),
    retrieve=extend_schema(tags=["Bookings"], summary="Get one of my bookings"),
    create=extend_schema(
        tags=["Bookings"], summary="Reserve seats on a flight", request=s.BookingCreateSerializer,
        responses={201: s.BookingSerializer},
        examples=[OpenApiExample("Two passengers", request_only=True, value={
            "flight": 1, "cabin": "ECONOMY", "contact_phone": "0712345678",
            "passengers": [{"full_name": "Amina Wanjiru", "id_number": "12345678"},
                           {"full_name": "Brian Otieno", "id_number": "23456789"}],
        })],
    ),
)
class BookingViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "reference"

    def get_queryset(self):
        return (
            Booking.objects.filter(user=self.request.user)
            .select_related("flight__origin", "flight__destination")
            .prefetch_related("passengers", "payments")
        )

    def get_serializer_class(self):
        return s.BookingCreateSerializer if self.action == "create" else s.BookingSerializer

    def create(self, request, *args, **kwargs):
        ser = s.BookingCreateSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        booking = ser.save()
        return Response(s.BookingSerializer(booking).data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["Bookings"], summary="Cancel a booking and release the seats", request=None,
                   responses={200: s.BookingSerializer})
    @action(detail=True, methods=["post"])
    def cancel(self, request, reference=None):
        booking = self.get_object()
        try:
            booking = cancel_booking(booking)
        except BookingError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(s.BookingSerializer(booking).data)


# --------------------------------------------------------------- payments
@extend_schema(
    tags=["Payments"], summary="Send an M-Pesa STK Push prompt",
    description="Triggers a payment prompt on the customer's phone. Poll the returned payment's status endpoint for the outcome.",
    request=s.StkPushRequestSerializer, responses={202: s.PaymentSerializer},
)
class StkPushView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        ser = s.StkPushRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        booking = get_object_or_404(Booking, reference=ser.validated_data["booking_reference"], user=request.user)
        try:
            payment = payment_services.initiate_payment(booking, ser.validated_data["phone"])
        except payment_services.PaymentError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(s.PaymentSerializer(payment).data, status=status.HTTP_202_ACCEPTED)


@extend_schema(tags=["Payments"], summary="Check a payment's status", responses={200: s.PaymentSerializer})
class PaymentStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        payment = get_object_or_404(Payment.objects.select_related("booking"), pk=pk, booking__user=request.user)
        payment = payment_services.refresh_status(payment)
        return Response(s.PaymentSerializer(payment).data)


@extend_schema(
    tags=["Payments"], summary="M-Pesa callback (called by Safaricom)", exclude=False,
    description="Webhook for Safaricom's Daraja API - not meant to be called by clients. "
                "The secret path segment must match `MPESA_CALLBACK_SECRET`.",
    request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT},
)
class MpesaCallbackView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request, secret):
        if secret != settings.MPESA["CALLBACK_SECRET"]:
            return Response({"ResultCode": 1, "ResultDesc": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        payment_services.handle_callback(request.data)
        # Daraja only needs a 200 with this shape
        return Response({"ResultCode": 0, "ResultDesc": "Accepted"})
