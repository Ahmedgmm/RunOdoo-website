import hashlib
import hmac
import json
import time
from unittest.mock import patch

import requests

from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.payment.tests.common import PaymentCommon
from odoo.addons.payment.tests.http_common import PaymentHttpCommon
from odoo.addons.payment_xpay.controllers.main import XPayController

SEND = "odoo.addons.payment.models.payment_provider.PaymentProvider._send_api_request"
RECORD = "odoo.addons.payment.models.payment_transaction.PaymentTransaction._record"


class XPayCommon(PaymentCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.provider = cls._prepare_provider("xpay", update_values={
            "xpay_secret_key": "sk_test_dummy",
            "xpay_webhook_secret": "whsec_dummy",
        })
        cls.currency = cls._enable_currency("USD")
        cls.amount = 29.0
        cls.payment_method_id = cls.provider.payment_method_ids.filtered(
            lambda pm: pm.code == "card"
        ).id


@tagged("post_install", "-at_install")
class TestXPay(XPayCommon, PaymentHttpCommon):
    def _session(self, tx, **values):
        return {
            "id": "cs_test_1", "object": "checkout.session", "status": "complete",
            "paymentStatus": "paid", "currency": "USD", "amountSubtotal": 2900,
            "amountTotal": 2900, "paymentIntentId": "pi_test_1",
            "metadata": {"odoo_reference": tx.reference}, **values,
        }

    def _sign(self, body, secret="whsec_dummy", ts=None):
        ts = str(ts or int(time.time()))
        sig = hmac.new(secret.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
        return f"t={ts},v1={sig}"

    def test_rendering_values_create_session(self):
        tx = self._create_transaction("redirect")
        session = {"id": "cs_test_1", "url": "https://checkout.xpay.app/c/cs_test_1"}
        with patch(SEND, return_value=session) as send:
            values = tx.with_context(payment_safe_write=True)._get_specific_rendering_values(None)
        self.assertEqual(values["api_url"], session["url"])
        self.assertEqual(tx.provider_reference, "cs_test_1")
        payload = send.call_args.kwargs["json"]
        self.assertEqual(payload["lineItems"][0]["priceData"]["unitAmount"], 2900)
        self.assertEqual(payload["currency"], "USD")
        self.assertEqual(payload["metadata"], {"odoo_reference": tx.reference})
        self.assertEqual(payload["paymentMethodTypes"], ["card"])
        self.assertIn(XPayController._return_url, payload["afterCompletion"]["redirect"]["url"])
        self.assertTrue(send.call_args.kwargs["idempotency_key"].endswith(tx.reference))

    def test_paid_session_sets_done(self):
        self._disable_process_patcher()
        tx = self._create_transaction("redirect")
        tx.with_context(payment_safe_write=True)._process(self._session(tx))
        self.assertEqual(tx.state, "done")
        self.assertEqual(tx.xpay_payment_intent_id, "pi_test_1")

    def test_wrong_amount_sets_error(self):
        self._disable_process_patcher()
        tx = self._create_transaction("redirect")
        tx.with_context(payment_safe_write=True)._process(self._session(tx, amountSubtotal=100))
        self.assertEqual(tx.state, "error")

    def test_fawry_unpaid_is_pending_then_expired_cancels(self):
        self._disable_process_patcher()
        tx = self._create_transaction("redirect")
        tx.with_context(payment_safe_write=True)._process(
            self._session(tx, paymentStatus="unpaid")
        )
        self.assertEqual(tx.state, "pending")
        tx2 = self._create_transaction("redirect", reference="ref-2")
        tx2.with_context(payment_safe_write=True)._process(
            self._session(tx2, status="expired", paymentStatus="unpaid")
        )
        self.assertEqual(tx2.state, "cancel")

    def test_signature(self):
        body = b'{"a":1}'
        self.assertTrue(self.provider._xpay_verify_signature(body, self._sign(body)))
        self.assertFalse(self.provider._xpay_verify_signature(body, self._sign(body, "whsec_x")))
        self.assertFalse(self.provider._xpay_verify_signature(body + b" ", self._sign(body)))
        old = int(time.time()) - 3600
        self.assertFalse(self.provider._xpay_verify_signature(body, self._sign(body, ts=old)))

    @mute_logger("odoo.addons.payment_xpay.controllers.main")
    def test_webhook_signed_records(self):
        tx = self._create_transaction("redirect")
        body = json.dumps({
            "id": "evt_1", "type": "checkout.session.completed",
            "data": {"object": self._session(tx)},
        }).encode()
        url = self._build_url(XPayController._webhook_url)
        with patch(RECORD) as record:
            ok = self.opener.post(url, data=body, headers={
                "Content-Type": "application/json", "XPay-Signature": self._sign(body),
            })
            bad = self.opener.post(url, data=body, headers={
                "Content-Type": "application/json", "XPay-Signature": "t=1,v1=00",
            })
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(bad.status_code, 403)
        self.assertEqual(record.call_count, 1)

    def test_return_reads_session_from_xpay(self):
        tx = self._create_transaction("redirect", provider_reference="cs_test_1")
        url = self._build_url(XPayController._return_url)
        with patch(SEND, return_value=self._session(tx)) as send, patch(RECORD) as record:
            self._make_http_get_request(url, params={"reference": tx.reference})
        self.assertEqual(send.call_args.args[:2], ("GET", "/checkout/sessions/cs_test_1"))
        self.assertEqual(record.call_count, 1)

    def test_refund_request(self):
        self._disable_process_patcher()
        tx = self._create_transaction("redirect", state="done", xpay_payment_intent_id="pi_test_1")
        refund = {"id": "re_1", "object": "refund", "status": "succeeded", "amount": 1000,
                  "currency": "USD"}
        with patch(SEND, return_value=refund) as send, patch(RECORD) as record:
            refund_tx = tx._refund(amount_to_refund=10.0)
        payload = send.call_args.kwargs["json"]
        self.assertEqual(payload["paymentIntentId"], "pi_test_1")
        self.assertEqual(payload["amount"], 1000)
        self.assertEqual(payload["metadata"]["odoo_reference"], refund_tx.reference)
        self.assertEqual(record.call_count, 1)
        refund_tx.with_context(payment_safe_write=True)._process(
            {**refund, "metadata": {"odoo_reference": refund_tx.reference}}
        )
        self.assertEqual(refund_tx.state, "done")

    def test_webhook_secret_is_not_logged(self):
        response = requests.Response()
        response.status_code = 201
        response._content = b'{"id":"we_1","secret":"whsec_live_value"}'
        with (
            patch("odoo.addons.payment.models.payment_provider.requests.request",
                  return_value=response),
            patch.object(type(self.provider), "get_base_url", return_value="https://example.com"),
            self.assertLogs("odoo.addons.payment.models.payment_provider", "INFO") as logs,
        ):
            self.provider.action_xpay_setup_webhook()
        self.assertEqual(self.provider.xpay_webhook_secret, "whsec_live_value")
        self.assertNotIn("whsec_live_value", "\n".join(logs.output))
