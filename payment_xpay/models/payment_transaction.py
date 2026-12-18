from urllib.parse import urlencode

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import urls

from odoo.addons.payment import utils as payment_utils
from odoo.addons.payment.logging import get_payment_logger
from odoo.addons.payment_xpay import const

_logger = get_payment_logger(__name__)


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    xpay_payment_intent_id = fields.Char(string="XPay Payment Intent", readonly=True, copy=False)

    # === PAYMENT REQUEST === #

    def _get_specific_rendering_values(self, processing_values):
        """Override of `payment`: create an XPay Checkout Session and redirect to its page."""
        if self.provider_code != "xpay":
            return super()._get_specific_rendering_values(processing_values)

        try:
            session = self._send_api_request(
                "POST",
                "/checkout/sessions",
                json=self._xpay_prepare_session_payload(),
                idempotency_key=f"odoo-{self.env.cr.dbname}-{self.reference}",
            )
        except ValidationError as error:
            self._set_error(str(error))
            return {}

        self.provider_reference = session["id"]
        return {"api_url": session["url"], "http_method": "get", "url_params": {}}

    def _xpay_prepare_session_payload(self):
        from odoo.addons.payment_xpay.controllers.main import XPayController

        base_url = self.provider_id.get_base_url()
        return_url = urls.urljoin(base_url, XPayController._return_url)
        query = urlencode({"reference": self.reference})
        payload = {
            "mode": "payment",
            "uiMode": "hosted",
            "submitType": "pay",
            "currency": self.currency_id.name,
            "lineItems": [{
                "priceData": {
                    "currency": self.currency_id.name,
                    "unitAmount": payment_utils.to_minor_currency_units(
                        self.amount, self.currency_id
                    ),
                    "productData": {"name": self.reference},
                },
                "quantity": 1,
            }],
            "afterCompletion": {
                "type": "redirect",
                "redirect": {"url": f"{return_url}?{query}"},
            },
            "cancelUrl": f"{return_url}?{query}&cancel=1",
            "metadata": {const.METADATA_REF: self.reference},
            "locale": "ar" if (self.partner_lang or "").startswith("ar") else "auto",
        }
        customer = {
            "name": self.partner_name or None,
            "email": self.partner_email or None,
            "phone": (self.partner_phone or "").replace(" ", "") or None,
        }
        customer = {k: v for k, v in customer.items() if v}
        if customer:
            payload["customerDetails"] = customer
        method_type = const.PAYMENT_METHODS_MAPPING.get(self.payment_method_code)
        if method_type:
            payload["paymentMethodTypes"] = [method_type]
        return payload

    def _send_refund_request(self):
        """Override of `payment` to refund the payment intent of the source transaction."""
        if self.provider_code != "xpay":
            return super()._send_refund_request()

        source_tx = self.source_transaction_id
        if not source_tx.xpay_payment_intent_id:
            raise ValidationError(self.env._("The XPay payment of %s is unknown.", source_tx.reference))
        refund = self._send_api_request(
            "POST",
            "/refunds",
            json={
                "paymentIntentId": source_tx.xpay_payment_intent_id,
                "amount": payment_utils.to_minor_currency_units(-self.amount, self.currency_id),
                "reason": "requested_by_customer",
                "metadata": {const.METADATA_REF: self.reference},
            },
            idempotency_key=f"odoo-{self.env.cr.dbname}-{self.reference}",
        )
        self._record(refund)

    # === PAYMENT DATA PROCESSING === #

    @api.model
    def _extract_reference(self, provider_code, payment_data):
        """Override of `payment` to read the reference from the XPay metadata."""
        if provider_code != "xpay":
            return super()._extract_reference(provider_code, payment_data)
        return payment_data.get("_odoo_reference") or (
            payment_data.get("metadata") or {}
        ).get(const.METADATA_REF)

    def _apply_updates(self, payment_data):
        """Override of `payment` to update the state from a Checkout Session or a Refund."""
        if self.provider_code != "xpay":
            return super()._apply_updates(payment_data)

        if payment_data.get("id"):
            self.provider_reference = payment_data["id"]
        event = payment_data.get("_event") or ""

        if payment_data.get("object") == "refund":
            status = payment_data.get("status")
            if status == "succeeded":
                self._set_done()
            elif status in ("pending", "requires_action"):
                self._set_pending()
            elif status in ("failed", "canceled"):
                self._set_error(self.env._(
                    "XPay refund %(status)s: %(msg)s",
                    status=status,
                    msg=payment_data.get("failureMessage") or payment_data.get("failureReason") or "",
                ))
            return

        # Checkout Session
        if payment_data.get("paymentIntentId"):
            self.xpay_payment_intent_id = payment_data["paymentIntentId"]
        status = payment_data.get("status")
        payment_status = payment_data.get("paymentStatus")
        if payment_status == "paid":
            self._set_done()
        elif event == "checkout.session.async_payment_failed":
            self._set_error(self.env._("The payment reference expired before it was paid."))
        elif status == "complete":  # Fawry: the customer still has to pay the reference.
            self._set_pending()
        elif status == "expired" or payment_data.get("isExpired"):
            self._set_canceled(self.env._("The customer left the XPay checkout."))
        else:
            _logger.info("XPay session %s still open for %s.", payment_data.get("id"), self.reference)

    def _extract_amount_data(self, payment_data):
        """Override of `payment` to compare the amount paid with the transaction."""
        if self.provider_code != "xpay":
            return super()._extract_amount_data(payment_data)
        if payment_data.get("object") == "refund":
            minor = payment_data.get("amount")
        else:  # amountTotal may include fees passed to the customer.
            minor = payment_data.get("amountSubtotal", payment_data.get("amountTotal"))
        if minor is None:
            return {"amount": None, "currency_code": payment_data.get("currency")}
        return {
            "amount": payment_utils.to_major_currency_units(float(minor), self.currency_id),
            "currency_code": payment_data.get("currency"),
        }
