"""Inbound webhook of the RunOdoo WhatsApp gateway (raw Evolution API v2 events).

URL: ``https://<env host><wa_gateway_webhook_path>?token=<wa_gateway_webhook_secret>``. The route is
registered on the default path and the configured one; only the configured path answers.
"""
import hmac
import json
import logging

from odoo import http
from odoo.http import request

from ..models.wa_gateway import DEFAULT_WEBHOOK_PATH, gateway_config

_logger = logging.getLogger(__name__)

ROUTES = sorted({DEFAULT_WEBHOOK_PATH, gateway_config()['webhook_path']})
MEDIA_KINDS = {
    'imageMessage': 'image', 'videoMessage': 'video', 'audioMessage': 'audio',
    'documentMessage': 'document', 'stickerMessage': 'sticker',
}


def _unwrap(message):
    """Evolution wraps some messages (ephemeral, view-once, document with caption)."""
    for key in ('ephemeralMessage', 'viewOnceMessage', 'viewOnceMessageV2', 'documentWithCaptionMessage'):
        inner = (message.get(key) or {}).get('message')
        if inner:
            message = {**inner, 'base64': message.get('base64') or inner.get('base64')}
    return message


def _sender(key):
    """Phone number of the chat, or None for groups / broadcasts."""
    jid = key.get('remoteJid') or ''
    if jid.endswith('@lid'):  # privacy ids: Evolution adds the phone JID alongside
        jid = key.get('remoteJidAlt') or key.get('senderPn') or ''
    if not jid.endswith('@s.whatsapp.net'):
        return None  # @g.us groups, status@broadcast, newsletters
    return jid.split('@')[0].split(':')[0]


def parse_upsert(data):
    """Evolution ``messages.upsert`` item → values for ``runodoo.wa.chat._wa_receive``, or None to skip."""
    key = data.get('key') or {}
    if key.get('fromMe'):
        return None  # sent from the phone itself (or echo of our own sends)
    sender = _sender(key)
    if not sender or not key.get('id'):
        return None
    message = _unwrap(data.get('message') or {})
    values = {'number': sender, 'wa_id': key['id'], 'name': data.get('pushName') or None,
              'timestamp': data.get('messageTimestamp'), 'kind': 'text', 'body': ''}
    text = message.get('conversation') or (message.get('extendedTextMessage') or {}).get('text')
    if text:
        values['body'] = text
    elif media_key := next((k for k in MEDIA_KINDS if k in message), None):
        kind, media = MEDIA_KINDS[media_key], message[media_key] or {}
        values.update(kind=kind, body=media.get('caption') or '')
        b64 = message.get('base64') or data.get('base64')
        if b64:
            mimetype = (media.get('mimetype') or 'application/octet-stream').split(';')[0]
            ext = mimetype.split('/')[-1] if '/' in mimetype else 'bin'
            values['attachment'] = {'name': media.get('fileName') or f"{kind}-{key['id']}.{ext}",
                                    'mimetype': mimetype, 'datas': b64}
    elif loc := message.get('locationMessage'):
        values.update(kind='location', body=' '.join(str(p) for p in (
            loc.get('name') or '', loc.get('degreesLatitude'), loc.get('degreesLongitude')) if p not in ('', None)))
    elif btn := message.get('buttonsResponseMessage') or message.get('templateButtonReplyMessage'):
        values.update(kind='button', body=btn.get('selectedDisplayText') or btn.get('selectedId') or '')
    elif not message or 'protocolMessage' in message or 'reactionMessage' in message:
        return None  # deletes, edits, reactions, receipts
    else:
        values.update(kind='other', body=(data.get('messageType') or 'unknown').replace('Message', ''))
    return values


def process_event(env, payload):
    """Handle one Evolution event (``env`` is superuser). Returns the number of stored messages."""
    event = (payload.get('event') or '').lower().replace('_', '.')
    data = payload.get('data')
    items = data if isinstance(data, list) else [data or {}]
    if event == 'messages.upsert':
        count = 0
        for item in items:
            values = parse_upsert(item) if isinstance(item, dict) else None
            if values and env['runodoo.wa.chat']._wa_receive(values):
                count += 1
        return count
    if event == 'connection.update':
        state = (items[0] or {}).get('state') if isinstance(items[0], dict) else None
        if state in ('open', 'connecting', 'close'):
            env['runodoo.wa.account']._get()._set_state(state)
    return 0


class WaGatewayWebhook(http.Controller):

    @http.route(ROUTES, type='http', auth='public', methods=['POST'], csrf=False, save_session=False)
    def wa_gateway_webhook(self, **kw):
        conf = gateway_config()
        secret = conf['webhook_secret']
        if request.httprequest.path != conf['webhook_path'] or not secret:
            return request.make_response('Not Found', status=404)
        token = request.httprequest.args.get('token') or ''
        if not hmac.compare_digest(token.encode(), secret.encode()):
            return request.make_response('Forbidden', status=403)
        try:
            payload = json.loads(request.httprequest.get_data() or b'{}')
        except ValueError:
            return request.make_response('Bad Request', status=400)
        if not isinstance(payload, dict):
            return request.make_response('Bad Request', status=400)
        env = request.env(su=True)
        try:
            with env.cr.savepoint():
                process_event(env, payload)
        except Exception:  # answer 200 anyway: Evolution would retry forever
            _logger.exception('WA gateway webhook processing failed')
        return request.make_response('OK', status=200)
