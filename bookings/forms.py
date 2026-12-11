from django import forms

from payments.mpesa import normalize_phone

from .models import Booking


class BookingForm(forms.Form):
    cabin = forms.ChoiceField(choices=Booking.Cabin.choices)
    contact_phone = forms.CharField(max_length=20, label="M-Pesa / contact phone")

    def clean_contact_phone(self):
        try:
            return normalize_phone(self.cleaned_data["contact_phone"])
        except ValueError:
            raise forms.ValidationError("Enter a valid Safaricom number, e.g. 0712 345 678.")
