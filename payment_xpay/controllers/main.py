import json
import pprint

from werkzeug.exceptions import Forbidden

from odoo import http
from odoo.exceptions import ValidationError
from odoo.http import request

from odoo.addons.payment import utils as payment_utils
from odoo.addons.payment.controllers.payment_status import PaymentStatus
from odoo.addons.payment.logging import get_payment_logger
from odoo.addons.payment_xpay import const

_logger = get_payment_logger(__name__, const.SENSITIVE_KEYS)


class XPayController(http.Controller):
    _return_url = "/payment/xpay/return"
    _webhook_url = "/payment/xpay/webhook"

    @http.route(_return_url, type="http", auth="public", methods=["GET"])
    def xpay_return_from_checkout(self, reference=None, cancel=None, **_kwargs):
        """The customer is back from the XPay checkout page (paid, or pressed back).

        The redirect carries no payment data: read the session from XPay with the secret key.
        """
        tx_sudo = request.env["payment.transaction"].sudo().search(
            [("reference", "=", reference or ""), ("provider_code", "=", "xpay")], limit=1
        )
        if tx_sudo and tx_sudo.provider_reference and tx_sudo.state in ("draft", "pending"):
            session_id = tx_sudo.provider_reference
            monitored = request.session.get(PaymentStatus.MONITORED_TX_ID_KEY) == tx_sudo.id
            try:
                session = tx_sudo._send_api_request(
                    "GET", f"/checkout/sessions/{session_id}"
                )
                if cancel and monitored and session.get("status") == "open":
                    session = tx_sudo._send_api_request(
                        "POST", f"/checkout/sessions/{session_id}/expire",
                    )
            except ValidationError:
                _logger.exception("Could not read XPay session %s.", session_id)
            else:
                if session.get("id") == session_id:
                    tx_sudo._record(session)
        return request.redirect("/payment/status")

    @http.route(_webhook_url, type="http", auth="public", methods=["POST"], csrf=False)
    def xpay_webhook(self):
        """Process an XPay event. The signature is checked with the provider of the transaction."""
        raw_body = request.httprequest.get_data()
        try:
            event = json.loads(raw_body)
            obj = dict(event["data"]["object"])
        except (ValueError, KeyError, TypeError):
            raise Forbidden() from None
        event_type = event.get("type", "")
        _logger.info("XPay event %s %s:\n%s", event_type, event.get("id"), pprint.pformat(obj))
        if not (event_type.startswith("checkout.session.") or event_type.startswith("refund.")):
            return request.make_json_response({"received": True})

        Tx = request.env["payment.transaction"].sudo()
        tx_sudo = Tx._search_by_reference("xpay", obj)
        source_tx = Tx
        if not tx_sudo and obj.get("object") == "refund" and obj.get("paymentIntentId"):
            # A refund made in the XPay dashboard: attach it to the paid transaction.
            source_tx = Tx.search([
                ("provider_code", "=", "xpay"),
                ("xpay_payment_intent_id", "=", obj["paymentIntentId"]),
                ("operation", "!=", "refund"),
            ], limit=1)
        provider = (tx_sudo or source_tx).provider_id
        if not provider:
            return request.make_json_response({"received": True})  # Not ours.

        signature = request.httprequest.headers.get("XPay-Signature", "")
        if not provider._xpay_verify_signature(raw_body, signature):
            _logger.warning("XPay event %s: bad signature.", event.get("id"))
            raise Forbidden()

        if not tx_sudo and source_tx:
            tx_sudo = Tx.search(
                [("provider_code", "=", "xpay"), ("provider_reference", "=", obj["id"])], limit=1
            )
            if not tx_sudo:
                amount = payment_utils.to_major_currency_units(obj["amount"], source_tx.currency_id)
                tx_sudo = source_tx._create_child_transaction(amount, is_refund=True)
                tx_sudo.provider_reference = obj["id"]
        obj["_odoo_reference"] = tx_sudo.reference
        obj["_event"] = event_type
        tx_sudo._record(obj)
        return request.make_json_response({"received": True})
