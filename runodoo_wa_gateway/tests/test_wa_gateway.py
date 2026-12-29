import json
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tools import config

from odoo.addons.runodoo_wa_gateway.controllers.webhook import parse_upsert, process_event

CONF = {'wa_gateway_url': 'http://gw.test/v1', 'wa_gateway_token': 'tok-1234',
        'wa_gateway_webhook_secret': 'sec-5678', 'wa_gateway_webhook_path': '/wa_gateway/webhook'}
REQUEST = 'odoo.addons.runodoo_wa_gateway.models.wa_gateway.requests.request'


class FakeResponse:
    def __init__(self, status=200, data=None):
        self.status_code = status
        self._data = data if data is not None else {}
        self.text = json.dumps(self._data)

    def json(self):
        return self._data


def upsert(number='201001234567', text='Hello', wa_id='WA1', name='Sara', **extra):
    data = {'key': {'remoteJid': f'{number}@s.whatsapp.net', 'fromMe': False, 'id': wa_id},
            'pushName': name, 'messageTimestamp': 1767000000, 'message': {'conversation': text}}
    data.update(extra)
    return {'event': 'messages.upsert', 'data': data}


class WaCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Chat = cls.env['runodoo.wa.chat']
        cls.sent = []

    def setUp(self):
        super().setUp()
        self.sent = []
        conf = patch.dict(config.options, CONF)
        conf.start()
        self.addCleanup(conf.stop)

        def fake_request(method, url, json=None, timeout=None, headers=None):
            self.sent.append({'method': method, 'url': url, 'json': json, 'headers': headers})
            return FakeResponse(200, {'key': {'id': f'OUT{len(self.sent)}'}})

        patcher = patch(REQUEST, side_effect=fake_request)
        self.mock_request = patcher.start()
        self.addCleanup(patcher.stop)


class TestGatewayClient(WaCase):

    def test_send_text(self):
        wa_id = self.env['runodoo.wa.gateway'].send_text('+20 100 123 4567', 'Hi')
        self.assertEqual(wa_id, 'OUT1')
        call = self.sent[0]
        self.assertEqual(call['url'], 'http://gw.test/v1/send/text')
        self.assertEqual(call['json'], {'number': '201001234567', 'text': 'Hi'})
        self.assertEqual(call['headers']['Authorization'], 'Bearer tok-1234')

    def test_send_media_kind(self):
        self.env['runodoo.wa.gateway'].send_media('201001234567', b'QUJD', 'application/pdf', 'a.pdf')
        self.assertEqual(self.sent[0]['json']['mediatype'], 'document')
        self.assertEqual(self.sent[0]['json']['media'], 'QUJD')

    def test_errors(self):
        self.mock_request.side_effect = lambda *a, **k: FakeResponse(429, {'error': 'too many'})
        with self.assertRaisesRegex(UserError, 'limit'):
            self.env['runodoo.wa.gateway'].send_text('201001234567', 'Hi')
        with patch.dict(config.options, {'wa_gateway_url': ''}):
            with self.assertRaisesRegex(UserError, 'not enabled'):
                self.env['runodoo.wa.gateway'].get_state()

    def test_connect_and_state(self):
        account = self.env['runodoo.wa.account']._get()
        self.mock_request.side_effect = lambda *a, **k: FakeResponse(200, {'base64': 'iVBOR'})
        action = account.action_connect()
        wiz = self.env['runodoo.wa.connect.wizard'].browse(action['res_id'])
        self.assertEqual(account.state, 'connecting')
        self.assertTrue(wiz.qr_data_uri.startswith('data:image/png;base64,'))
        self.mock_request.side_effect = lambda *a, **k: FakeResponse(200, {'instance': {'state': 'open'}})
        account.action_check()
        self.assertEqual(account.state, 'open')
        self.assertEqual(account.gateway_token_masked[-4:], '1234')


class TestInbound(WaCase):

    def test_text_creates_chat_and_matches_partner(self):
        partner = self.env['res.partner'].create({'name': 'Sara Ali', 'phone': '+20 100 123 4567'})
        self.assertEqual(process_event(self.env, upsert()), 1)
        chat = self.Chat.search([('number', '=', '201001234567')])
        self.assertEqual(chat.partner_id, partner)
        self.assertEqual(chat.name, 'Sara')
        msg = chat.message_ids
        self.assertEqual((msg.direction, msg.body, msg.wa_id), ('in', 'Hello', 'WA1'))
        self.assertTrue(chat.last_incoming_date)

    def test_duplicates_groups_and_own_messages(self):
        process_event(self.env, upsert())
        self.assertEqual(process_event(self.env, upsert()), 0)  # same id again
        group = upsert(wa_id='G1')
        group['data']['key']['remoteJid'] = '1203630@g.us'
        self.assertEqual(process_event(self.env, group), 0)
        own = upsert(wa_id='O1')
        own['data']['key']['fromMe'] = True
        self.assertEqual(process_event(self.env, own), 0)
        self.assertEqual(self.Chat.search_count([]), 1)

    def test_media_and_lid(self):
        payload = upsert(wa_id='M1', message={'imageMessage': {'caption': 'error', 'mimetype': 'image/jpeg'},
                                              'base64': 'QUJD'})
        payload['data']['key'].update(remoteJid='123@lid', remoteJidAlt='201009999999@s.whatsapp.net')
        values = parse_upsert(payload['data'])
        self.assertEqual((values['number'], values['kind'], values['body']), ('201009999999', 'image', 'error'))
        process_event(self.env, payload)
        msg = self.Chat.search([('number', '=', '201009999999')]).message_ids
        self.assertEqual(msg.attachment_ids.mimetype, 'image/jpeg')

    def test_connection_update(self):
        account = self.env['runodoo.wa.account']._get()
        account.state = 'open'
        process_event(self.env, {'event': 'CONNECTION_UPDATE', 'data': {'state': 'close'}})
        self.assertEqual(account.state, 'close')
        self.assertTrue(self.env['mail.message'].search([
            ('model', '=', account._name), ('res_id', '=', account.id), ('subject', '=', 'WhatsApp disconnected')]))

    def test_reply_from_chat(self):
        chat = self.Chat._get_or_create('201001234567')
        chat.reply_text = 'We are on it'
        chat.action_send_reply()
        out = chat.message_ids.filtered(lambda m: m.direction == 'out')
        self.assertEqual((out.state, out.wa_id, out.body), ('sent', 'OUT1', 'We are on it'))
        self.assertFalse(chat.reply_text)

    def test_send_error_kept(self):
        self.mock_request.side_effect = lambda *a, **k: FakeResponse(503)
        chat = self.Chat._get_or_create('201001234567')
        with self.assertRaises(UserError):
            chat._wa_send('x')
        msg = chat._wa_send('x', raise_error=False)
        self.assertEqual(msg.state, 'error')

    def test_new_partner(self):
        chat = self.Chat._get_or_create('201007777777', 'Omar')
        partner = chat._get_or_create_partner()
        self.assertEqual((partner.name, partner.phone), ('Omar', '+201007777777'))


@tagged('post_install', '-at_install')
class TestWebhookRoute(HttpCase):

    def setUp(self):
        super().setUp()
        conf = patch.dict(config.options, CONF)
        conf.start()
        self.addCleanup(conf.stop)

    def _post(self, token, payload):
        return self.url_open(f'/wa_gateway/webhook?token={token}', data=json.dumps(payload),
                             headers={'Content-Type': 'application/json'})

    def test_token(self):
        self.assertEqual(self._post('wrong', upsert()).status_code, 403)
        with patch.dict(config.options, {'wa_gateway_webhook_secret': ''}):
            self.assertEqual(self._post('sec-5678', upsert()).status_code, 404)
        self.assertEqual(self._post('sec-5678', upsert(wa_id='HTTP1')).status_code, 200)
        self.assertTrue(self.env['runodoo.wa.message'].search([('wa_id', '=', 'HTTP1')]))
