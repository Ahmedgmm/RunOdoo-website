import hashlib
import hmac
import time

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import urls

from odoo.addons.payment.logging import get_payment_logger
from odoo.addons.payment_xpay import const

_logger = get_payment_logger(__name__)


class PaymentProvider(models.Model):
    _inherit = "payment.provider"

    code = fields.Selection(selection_add=[("xpay", "XPay")], ondelete={"xpay": "set default"})
    xpay_secret_key = fields.Char(
        string="XPay Secret Key",
        help="sk_test_… in test mode, sk_live_… in live mode (XPay → Developers → API keys).",
        required_if_provider="xpay",
        copy=False,
        groups="base.group_system",
    )
    xpay_webhook_secret = fields.Char(
        string="XPay Webhook Signing Secret",
        help="whsec_… of the webhook endpoint. Filled in by 'Set up webhook'.",
        copy=False,
        groups="base.group_system",
    )
    xpay_webhook_id = fields.Char(string="XPay Webhook Endpoint", copy=False, readonly=True)

    # === COMPUTE METHODS === #

    def _compute_feature_support_fields(self):
        """Override of `payment` to enable refunds."""
        super()._compute_feature_support_fields()
        self.filtered(lambda p: p.code == "xpay").update({"support_refund": "partial"})

    # === CONSTRAINT METHODS === #

    @api.constrains("is_live", "xpay_secret_key")
    def _check_xpay_key_matches_mode(self):
        for provider in self.sudo().filtered(lambda p: p.code == "xpay" and p.xpay_secret_key):
            key = provider.xpay_secret_key
            if not provider.is_live and key.startswith("sk_live_"):
                raise ValidationError(self.env._("XPay test mode needs a test key (sk_test_…)."))
            if provider.is_live and key.startswith("sk_test_"):
                raise ValidationError(self.env._("XPay live mode needs a live key (sk_live_…)."))

    # === BUSINESS METHODS === #

    def _get_supported_currencies(self):
        """Override of `payment` to return the currencies XPay prices sessions in."""
        supported_currencies = super()._get_supported_currencies()
        if self.code == "xpay":
            supported_currencies = supported_currencies.filtered(
                lambda c: c.name in const.SUPPORTED_CURRENCIES
            )
        return supported_currencies

    def _get_default_payment_method_codes(self):
        """Override of `payment` to return the default payment method codes."""
        self.ensure_one()
        if self.code != "xpay":
            return super()._get_default_payment_method_codes()
        return const.DEFAULT_PAYMENT_METHOD_CODES

    # === ACTION METHODS === #

    def action_xpay_check_connection(self):
        """Call GET /account with the secret key and report the account it belongs to."""
        self.ensure_one()
        account = self._send_api_request("GET", "/account")
        key = account.get("apiKey") or {}
        name = account.get("displayName") or account.get("id")
        return self._xpay_notify(
            self.env._("Connected to XPay"),
            self.env._(
                "Account %(name)s, %(mode)s mode.",
                name=name or "?",
                mode=key.get("mode") or ("live" if account.get("livemode") else "test"),
            ),
        )

    def action_xpay_setup_webhook(self):
        """Create (or replace) the XPay webhook endpoint pointing to this database."""
        self.ensure_one()
        from odoo.addons.payment_xpay.controllers.main import XPayController

        url = urls.urljoin(self.get_base_url(), XPayController._webhook_url)
        if not url.startswith("https://"):
            raise UserError(self.env._(
                "XPay only calls https addresses; this database's address is %s.", url
            ))
        if self.xpay_webhook_id:
            try:
                self._send_api_request("DELETE", f"/webhook-endpoints/{self.xpay_webhook_id}")
            except ValidationError:
                _logger.warning("Could not delete old XPay webhook %s.", self.xpay_webhook_id)
        endpoint = self._send_api_request("POST", "/webhook-endpoints", json={
            "url": url,
            "description": f"Odoo {self.env.cr.dbname}",
            "enabledEvents": const.WEBHOOK_EVENTS,
        })
        self.sudo().write({
            "xpay_webhook_id": endpoint["id"],
            "xpay_webhook_secret": endpoint["secret"],
        })
        return self._xpay_notify(
            self.env._("Webhook set up"), self.env._("XPay will send events to %s.", url)
        )

    def _xpay_notify(self, title, message):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"type": "success", "title": title, "message": message, "sticky": False},
        }

    # === REQUEST HELPERS === #

    def _build_request_url(self, endpoint, **kwargs):
        """Override of `payment` to build the request URL."""
        if self.code != "xpay":
            return super()._build_request_url(endpoint, **kwargs)
        return f"{const.API_URL}{endpoint}"

    def _build_request_headers(self, method, endpoint, payload, idempotency_key=None, **kwargs):
        """Override of `payment` to build the request headers."""
        if self.code != "xpay":
            return super()._build_request_headers(method, endpoint, payload, **kwargs)
        headers = {"Authorization": f"Bearer {self.sudo().xpay_secret_key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def _parse_response_content(self, response, **kwargs):
        """Override of `payment`: DELETE may answer without a body."""
        if self.code != "xpay":
            return super()._parse_response_content(response, **kwargs)
        return response.json() if response.content else {}

    def _parse_response_error(self, response):
        """Override of `payment` to return XPay's error message."""
        if self.code != "xpay":
            return super()._parse_response_error(response)
        content = response.json()
        error = content.get("error") if isinstance(content.get("error"), dict) else content
        message = error.get("message") or response.text
        if isinstance(message, list):
            message = "; ".join(map(str, message))
        code = error.get("code")
        return f"{message} ({code})" if code else message

    # === WEBHOOK SIGNATURE === #

    def _xpay_verify_signature(self, raw_body, header):
        """Check an `XPay-Signature: t=…,v1=…` header against the raw request body.

        :param bytes raw_body: The request body as received.
        :param str header: The XPay-Signature header.
        :return: Whether the signature is valid and recent.
        :rtype: bool
        """
        self.ensure_one()
        secret = self.sudo().xpay_webhook_secret
        if not secret or not header:
            return False
        timestamp, signatures = None, []
        for part in header.split(","):
            key, _sep, value = part.strip().partition("=")
            if key == "t":
                timestamp = value
            elif key == "v1":
                signatures.append(value)
        if not timestamp or not timestamp.isdigit() or not signatures:
            return False
        if abs(time.time() - int(timestamp)) > const.WEBHOOK_TOLERANCE:
            return False
        expected = hmac.new(
            secret.encode(), timestamp.encode() + b"." + raw_body, hashlib.sha256
        ).hexdigest()
        return any(hmac.compare_digest(expected, sig) for sig in signatures)
