from odoo.addons.payment.const import SENSITIVE_KEYS as PAYMENT_SENSITIVE_KEYS

# https://docs.xpay.app/en/api-reference
API_URL = "https://api.xpay.app"

# Odoo payment method code -> XPay `paymentMethodTypes` value.
PAYMENT_METHODS_MAPPING = {"card": "card", "fawry": "fawry", "valu": "valu"}

DEFAULT_PAYMENT_METHOD_CODES = {"card", "visa", "mastercard"}

# Currencies a checkout session accepts (`currency` enum of POST /checkout/sessions).
SUPPORTED_CURRENCIES = [
    "EGP", "USD", "EUR", "GBP", "SAR", "AED", "QAR", "KWD", "JOD", "OMR", "BHD", "AUD", "CAD",
    "CNY",
]

# Events the webhook endpoint created from Odoo subscribes to.
WEBHOOK_EVENTS = [
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
    "checkout.session.async_payment_failed",
    "checkout.session.expired",
    "refund.created",
    "refund.updated",
    "refund.failed",
]

# Webhook signatures older than this (seconds) are refused (replay protection).
WEBHOOK_TOLERANCE = 300

# Key of the transaction reference in the XPay `metadata` objects.
METADATA_REF = "odoo_reference"

# Never logged: the webhook signing secret and the session/payment intent client secrets.
SENSITIVE_KEYS = {"secret", "clientSecret"}
PAYMENT_SENSITIVE_KEYS.update(SENSITIVE_KEYS)  # The request/response logs of `payment`.
