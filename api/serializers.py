from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from bookings.models import Booking, Passenger
from bookings.services import BookingError, create_booking
from flights.models import Airport, Flight
from payments.models import Payment
from payments.mpesa import normalize_phone


class AirportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Airport
        fields = ["id", "code", "name", "city", "country"]


class FlightSerializer(serializers.ModelSerializer):
    origin = AirportSerializer(read_only=True)
    destination = AirportSerializer(read_only=True)
    duration_minutes = serializers.IntegerField(read_only=True)
    duration_display = serializers.CharField(read_only=True)
    is_bookable = serializers.BooleanField(read_only=True)

    class Meta:
        model = Flight
        fields = [
            "id", "flight_number", "origin", "destination", "departure_time", "arrival_time",
            "duration_minutes", "duration_display", "aircraft", "economy_price", "business_price",
            "seats_available", "status", "is_bookable",
        ]


class PassengerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Passenger
        fields = ["full_name", "id_number", "seat"]
        read_only_fields = ["seat"]


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ["id", "phone", "amount", "status", "mpesa_receipt", "result_desc", "created_at"]
        read_only_fields = fields


class BookingSerializer(serializers.ModelSerializer):
    flight = FlightSerializer(read_only=True)
    passengers = PassengerSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    cabin_display = serializers.CharField(source="get_cabin_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    can_pay = serializers.BooleanField(read_only=True)
    can_cancel = serializers.BooleanField(read_only=True)

    class Meta:
        model = Booking
        fields = [
            "reference", "flight", "cabin", "cabin_display", "status", "status_display", "contact_phone",
            "total_amount", "passengers", "payments", "can_pay", "can_cancel", "created_at",
        ]
        read_only_fields = fields


class BookingCreateSerializer(serializers.Serializer):
    flight = serializers.PrimaryKeyRelatedField(queryset=Flight.objects.all(), help_text="Flight ID")
    cabin = serializers.ChoiceField(choices=Booking.Cabin.choices, default=Booking.Cabin.ECONOMY)
    contact_phone = serializers.CharField(max_length=20, help_text="Safaricom number, e.g. 0712345678")
    passengers = PassengerSerializer(many=True, allow_empty=False, max_length=9)

    def validate_contact_phone(self, value):
        try:
            return normalize_phone(value)
        except ValueError:
            raise serializers.ValidationError("Enter a valid Safaricom number, e.g. 0712345678.")

    def create(self, validated_data):
        try:
            return create_booking(
                user=self.context["request"].user,
                flight_id=validated_data["flight"].pk,
                cabin=validated_data["cabin"],
                passengers=validated_data["passengers"],
                contact_phone=validated_data["contact_phone"],
            )
        except BookingError as exc:
            raise serializers.ValidationError({"detail": str(exc)})


class StkPushRequestSerializer(serializers.Serializer):
    booking_reference = serializers.CharField(help_text="e.g. SJ7K2M9Q")
    phone = serializers.CharField(max_length=20, help_text="Phone to receive the M-Pesa prompt, e.g. 0712345678")


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["username", "email", "first_name", "last_name", "password"]
        extra_kwargs = {"email": {"required": True}, "first_name": {"required": True}, "last_name": {"required": True}}

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.lower()

    def validate(self, attrs):
        validate_password(attrs["password"], User(**{k: v for k, v in attrs.items() if k != "password"}))
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class TokenResponseSerializer(serializers.Serializer):
    token = serializers.CharField()
    username = serializers.CharField()
