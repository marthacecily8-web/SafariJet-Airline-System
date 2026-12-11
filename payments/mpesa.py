"""Thin client for the Safaricom Daraja API (M-Pesa Express / STK Push)."""
import base64
import logging
import re
from datetime import datetime

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

BASE_URLS = {
    "sandbox": "https://sandbox.safaricom.co.ke",
    "production": "https://api.safaricom.co.ke",
}


class MpesaError(Exception):
    """Raised when Daraja rejects a request or can't be reached."""


def normalize_phone(raw):
    """Return a phone in 2547XXXXXXXX / 2541XXXXXXXX form or raise ValueError."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 10 and digits.startswith("0"):
        digits = "254" + digits[1:]
    elif len(digits) == 9 and digits[0] in "17":
        digits = "254" + digits
    if not re.fullmatch(r"254[17]\d{8}", digits):
        raise ValueError("Invalid Kenyan mobile number")
    return digits


def callback_url():
    cfg = settings.MPESA
    return f"{cfg['CALLBACK_BASE_URL']}/api/payments/mpesa/callback/{cfg['CALLBACK_SECRET']}/"


class MpesaClient:
    def __init__(self, cfg=None):
        self.cfg = cfg or settings.MPESA
        self.base_url = BASE_URLS.get(self.cfg["ENV"], BASE_URLS["sandbox"])

    # -- helpers -----------------------------------------------------------
    @staticmethod
    def _timestamp():
        return datetime.now().strftime("%Y%m%d%H%M%S")

    def _password(self, timestamp):
        raw = f"{self.cfg['SHORTCODE']}{self.cfg['PASSKEY']}{timestamp}"
        return base64.b64encode(raw.encode()).decode()

    def access_token(self):
        token = cache.get("mpesa_access_token")
        if token:
            return token
        if not (self.cfg["CONSUMER_KEY"] and self.cfg["CONSUMER_SECRET"]):
            raise MpesaError("M-Pesa credentials are not configured.")
        try:
            r = requests.get(
                f"{self.base_url}/oauth/v1/generate?grant_type=client_credentials",
                auth=(self.cfg["CONSUMER_KEY"], self.cfg["CONSUMER_SECRET"]),
                timeout=20,
            )
            r.raise_for_status()
            token = r.json()["access_token"]
        except (requests.RequestException, KeyError, ValueError) as exc:
            logger.exception("Daraja auth failed")
            raise MpesaError("Could not authenticate with M-Pesa.") from exc
        cache.set("mpesa_access_token", token, 3300)  # tokens last 1 hour
        return token

    def _post(self, path, payload):
        try:
            r = requests.post(
                f"{self.base_url}{path}",
                json=payload,
                headers={"Authorization": f"Bearer {self.access_token()}"},
                timeout=30,
            )
            data = r.json()
        except requests.RequestException as exc:
            logger.exception("Daraja request failed")
            raise MpesaError("Could not reach M-Pesa. Please try again.") from exc
        except ValueError as exc:
            raise MpesaError("M-Pesa returned an unreadable response.") from exc
        if r.status_code >= 400:
            logger.warning("Daraja error %s: %s", r.status_code, data)
            raise MpesaError(data.get("errorMessage") or data.get("ResponseDescription") or "M-Pesa rejected the request.")
        return data

    # -- API calls ---------------------------------------------------------
    def stk_push(self, *, phone, amount, account_reference, description="SafariJet"):
        ts = self._timestamp()
        payload = {
            "BusinessShortCode": self.cfg["SHORTCODE"],
            "Password": self._password(ts),
            "Timestamp": ts,
            "TransactionType": self.cfg["TRANSACTION_TYPE"],
            "Amount": int(amount),
            "PartyA": phone,
            "PartyB": self.cfg["SHORTCODE"],
            "PhoneNumber": phone,
            "CallBackURL": callback_url(),
            "AccountReference": account_reference[:12],
            "TransactionDesc": description[:13],
        }
        data = self._post("/mpesa/stkpush/v1/processrequest", payload)
        if str(data.get("ResponseCode")) != "0":
            raise MpesaError(data.get("ResponseDescription", "STK push was not accepted."))
        return data

    def stk_query(self, checkout_request_id):
        ts = self._timestamp()
        payload = {
            "BusinessShortCode": self.cfg["SHORTCODE"],
            "Password": self._password(ts),
            "Timestamp": ts,
            "CheckoutRequestID": checkout_request_id,
        }
        return self._post("/mpesa/stkpushquery/v1/query", payload)
