"""HTTP client of the RunOdoo shared WhatsApp gateway (platform WA proxy, ``/v1``).

The platform writes the settings into odoo.conf (``wa_gateway_url``, ``wa_gateway_token``,
``wa_gateway_webhook_secret``, ``wa_gateway_webhook_path``). Endpoints: ``POST /send/text``,
``POST /send/media`` (base64 only), ``GET /qr``, ``GET /state``, ``POST /logout``.
Errors: 403 not enabled, 429 rate limit, 503 gateway down.
"""
import logging
import re

import requests

from odoo import api, models
from odoo.exceptions import UserError
from odoo.tools import config

_logger = logging.getLogger(__name__)

DEFAULT_WEBHOOK_PATH = '/wa_gateway/webhook'
GATEWAY_TIMEOUT = 30
WA_STATES = [('open', 'Connected'), ('connecting', 'Connecting'), ('close', 'Disconnected'), ('unknown', 'Unknown')]


def gateway_config():
    """Gateway settings from odoo.conf (empty strings when the env is not enabled)."""
    return {
        'url': (config.get('wa_gateway_url') or '').rstrip('/'),
        'token': config.get('wa_gateway_token') or '',
        'webhook_secret': config.get('wa_gateway_webhook_secret') or '',
        'webhook_path': config.get('wa_gateway_webhook_path') or DEFAULT_WEBHOOK_PATH,
    }


def gateway_available():
    conf = gateway_config()
    return bool(conf['url'] and conf['token'])


def mask(secret):
    return f'••••••{secret[-4:]}' if secret else ''


def normalize_number(value):
    """Digits only, no leading 00 / +; JIDs (``2010...@s.whatsapp.net``) lose their suffix."""
    digits = re.sub(r'\D', '', str(value or '').split('@')[0].split(':')[0])
    return digits[2:] if digits.startswith('00') else digits


def same_number(a, b):
    """Loose match (last 9 digits) so local and international forms of one number match."""
    a, b = normalize_number(a), normalize_number(b)
    return bool(a and b) and (a == b or (len(a) >= 9 and len(b) >= 9 and a[-9:] == b[-9:]))


class WaGateway(models.AbstractModel):
    _name = 'runodoo.wa.gateway'
    _description = 'WhatsApp Gateway Client'

    @api.model
    def _request(self, method, path, payload=None):
        conf = gateway_config()
        if not (conf['url'] and conf['token']):
            raise UserError(self.env._('The WhatsApp gateway is not enabled on this server. Ask the platform '
                                       'administrator to enable it.'))
        try:
            resp = requests.request(method, conf['url'] + path, json=payload, timeout=GATEWAY_TIMEOUT,
                                    headers={'Authorization': f"Bearer {conf['token']}"})
        except requests.RequestException as e:
            raise UserError(self.env._('Cannot reach the WhatsApp gateway: %s', e)) from e
        try:
            data = resp.json()
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {'data': data}
        if resp.status_code == 429:
            raise UserError(self.env._('WhatsApp gateway limit reached (messages per minute or per day). '
                                       'Try again later. %s', data.get('error') or ''))
        if resp.status_code == 403:
            raise UserError(self.env._('The WhatsApp gateway refused the request (not enabled for this '
                                       'environment or wrong token).'))
        if resp.status_code == 503:
            raise UserError(self.env._('The WhatsApp gateway is down. Try again later.'))
        if resp.status_code >= 400:
            raise UserError(self.env._('WhatsApp gateway error %(code)s: %(msg)s', code=resp.status_code,
                                       msg=data.get('error') or data.get('message') or (resp.text or '')[:300]))
        return data

    @api.model
    def _message_id(self, data):
        inner = data.get('data') if isinstance(data.get('data'), dict) else {}
        key = data.get('key') or inner.get('key') or {}
        return key.get('id') or data.get('id') or False

    @api.model
    def _parse_state(self, data):
        inst = data.get('instance') if isinstance(data.get('instance'), dict) else {}
        inner = data.get('data') if isinstance(data.get('data'), dict) else {}
        state = inst.get('state') or data.get('state') or inner.get('state')
        return state if state in dict(WA_STATES) else 'unknown'

    # ------------------------------------------------------------------
    @api.model
    def send_text(self, number, text):
        """Send a text; returns the WhatsApp message id (or False)."""
        data = self._request('POST', '/send/text', {'number': normalize_number(number), 'text': text})
        return self._message_id(data)

    @api.model
    def send_media(self, number, datas, mimetype, filename, caption=''):
        """Send a file. ``datas``: base64 (str or bytes; the proxy accepts no URLs)."""
        if isinstance(datas, bytes):
            datas = datas.decode()
        main = (mimetype or '').split('/')[0]
        mediatype = main if main in ('image', 'video', 'audio') else 'document'
        data = self._request('POST', '/send/media', {
            'number': normalize_number(number), 'mediatype': mediatype, 'media': datas,
            'mimetype': mimetype or 'application/octet-stream', 'fileName': filename or 'file',
            'caption': caption or ''})
        return self._message_id(data)

    @api.model
    def get_qr(self):
        """Returns ``(state, qr_data_uri)``."""
        data = self._request('GET', '/qr')
        state = self._parse_state(data)
        qr = data.get('base64') or (data.get('qrcode') or {}).get('base64') or ''
        if qr and not qr.startswith('data:'):
            qr = 'data:image/png;base64,' + qr
        if state == 'unknown' and qr:
            state = 'connecting'
        return state, qr

    @api.model
    def get_state(self):
        return self._parse_state(self._request('GET', '/state'))

    @api.model
    def logout(self):
        self._request('POST', '/logout')
        return True
