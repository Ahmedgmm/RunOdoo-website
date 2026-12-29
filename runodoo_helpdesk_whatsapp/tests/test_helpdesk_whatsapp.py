import json
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user
from odoo.tools import config

from odoo.addons.runodoo_wa_gateway.controllers.webhook import process_event

CONF = {'wa_gateway_url': 'http://gw.test/v1', 'wa_gateway_token': 'tok',
        'wa_gateway_webhook_secret': 'sec', 'wa_gateway_webhook_path': '/wa_gateway/webhook'}
REQUEST = 'odoo.addons.runodoo_wa_gateway.models.wa_gateway.requests.request'


class FakeResponse:
    status_code = 200
    text = '{}'

    def __init__(self, n):
        self._data = {'key': {'id': f'OUT{n}'}}

    def json(self):
        return self._data


class HelpdeskWaCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.agent = cls.env.ref('runodoo_helpdesk_whatsapp.ai_main')
        cls.agent.write({'api_key': 'sk-test', 'ai_enabled': True, 'work_hour_start': 0, 'work_hour_end': 24,
                         'reminder_hours': 24, 'reminder_max': 2})
        cls.support = new_test_user(cls.env, 'hd_wa_agent', groups='runodoo_helpdesk.group_helpdesk_user')
        cls.t_down = cls.env.ref('runodoo_helpdesk.type_env_down')
        cls.t_billing = cls.env.ref('runodoo_helpdesk.type_billing')
        cls.s_new = cls.env.ref('runodoo_helpdesk.stage_new')
        cls.s_progress = cls.env.ref('runodoo_helpdesk.stage_in_progress')
        cls.s_waiting = cls.env.ref('runodoo_helpdesk.stage_waiting')
        cls.s_solved = cls.env.ref('runodoo_helpdesk.stage_solved')

    def setUp(self):
        super().setUp()
        self.sent, self.ai_calls, self.ai_answers = [], [], []
        for p in (patch.dict(config.options, CONF),
                  patch(REQUEST, side_effect=self._fake_request),
                  patch.object(type(self.env['runodoo.helpdesk.wa.ai']), '_ai_generate', self._fake_ai)):
            p.start()
            self.addCleanup(p.stop)
        self.wa_n = 0

    def _fake_request(self, method, url, json=None, timeout=None, headers=None):
        self.sent.append(json)
        return FakeResponse(len(self.sent))

    def _fake_ai(self, system, messages, schema):
        self.ai_calls.append({'system': system, 'content': messages[0]['content'], 'schema': schema})
        answer = self.ai_answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer, answer is None

    def _incoming(self, text, number='201001234567', name='Sara'):
        self.wa_n += 1
        process_event(self.env, {'event': 'messages.upsert', 'data': {
            'key': {'remoteJid': f'{number}@s.whatsapp.net', 'fromMe': False, 'id': f'IN{number}-{self.wa_n}'},
            'pushName': name, 'message': {'conversation': text}}})
        return self.env['runodoo.wa.chat'].search([('number', '=', number)])

    def _cron(self):
        self.env['runodoo.wa.chat']._cron_wa_helpdesk()

    def _texts(self):
        return [s['text'] for s in self.sent if s and 'text' in s]

    def _support_ticket(self, text='My site is down since this morning'):
        self.ai_answers.append({'is_support': True, 'ticket_type': self.t_down.name, 'priority': '3',
                                'subject': 'Site down', 'summary': 'The customer site returns errors.',
                                'reply': 'Sorry about that, we opened a ticket.'})
        chat = self._incoming(text)
        self._cron()
        return chat, chat.ticket_ids


class TestClassification(HelpdeskWaCase):

    def test_support_chat_opens_ticket(self):
        chat, ticket = self._support_ticket()
        self.assertEqual(len(ticket), 1)
        self.assertEqual((ticket.channel, ticket.ticket_type_id, ticket.team_id, ticket.priority),
                         ('whatsapp', self.t_down, self.t_down.team_id, '3'))
        self.assertEqual(ticket.name, 'Site down')
        self.assertIn('returns errors', ticket.description)
        self.assertIn('My site is down', ticket.description)
        # unknown number: new contact with the phone
        self.assertEqual(ticket.partner_id.phone, '+201001234567')
        self.assertEqual(ticket.partner_id.name, 'Sara')
        # acknowledgement on WhatsApp, with the ticket number added by the code
        self.assertEqual(len(self._texts()), 1)
        self.assertIn('Sorry about that', self._texts()[0])
        self.assertIn(ticket.ticket_ref, self._texts()[0])
        self.assertEqual(chat.ai_last_decision, 'ticket')
        self.assertFalse(chat.ai_pending)
        # the prompt holds the chat as data and the ticket types as an enum
        self.assertIn('My site is down', self.ai_calls[0]['content'])
        self.assertIn(self.t_down.name, self.ai_calls[0]['schema']['properties']['ticket_type']['enum'])
        self.assertIn('Never share anything about other customers', self.ai_calls[0]['system'])

    def test_greeting_then_request(self):
        self.ai_answers.append({'is_support': False, 'ticket_type': 'other', 'priority': '0', 'subject': '',
                                'summary': '', 'reply': 'Hello! How can we help?'})
        chat = self._incoming('Hi')
        self._cron()
        self.assertFalse(chat.ticket_ids)
        self.assertEqual(self._texts(), ['Hello! How can we help?'])
        self.assertEqual(chat.ai_last_decision, 'not_support')
        # second message: the AI reads both, plus its own reply
        self.ai_answers.append({'is_support': True, 'ticket_type': self.t_billing.name, 'priority': '1',
                                'subject': 'Invoice question', 'summary': 'Asks about an invoice.', 'reply': ''})
        self._incoming('I was charged twice')
        self._cron()
        self.assertIn('Hello! How can we help?', self.ai_calls[1]['content'])
        self.assertIn('charged twice', self.ai_calls[1]['content'])
        self.assertEqual(chat.ticket_ids.team_id, self.t_billing.team_id)
        self.assertIn(chat.ticket_ids.ticket_ref, self._texts()[-1])  # fallback acknowledgement

    def test_other_chats_not_in_prompt(self):
        self.ai_answers.append({'is_support': False, 'ticket_type': 'other', 'priority': '0', 'subject': '',
                                'summary': '', 'reply': ''})
        self._incoming('Secret of customer A', number='201111111111')
        self._cron()
        self._support_ticket('Customer B problem')
        self.assertNotIn('Secret of customer A', self.ai_calls[1]['content'])

    def test_existing_partner_reused(self):
        partner = self.env['res.partner'].create({'name': 'Known', 'phone': '+20 100 123 4567',
                                                  'email': 'known@example.com'})
        _chat, ticket = self._support_ticket()
        self.assertEqual(ticket.partner_id, partner)

    def test_ai_error_still_opens_ticket(self):
        self.ai_answers.append(UserError('Claude API error 500'))
        chat = self._incoming('hello?')
        self._cron()
        self.assertEqual(len(chat.ticket_ids), 1)
        self.assertEqual(chat.ticket_ids.team_id, self.agent.default_team_id)
        self.assertTrue(chat.ai_last_error)

    def test_refusal_opens_ticket(self):
        self.ai_answers.append(None)
        chat = self._incoming('something')
        self._cron()
        self.assertEqual(len(chat.ticket_ids), 1)

    def test_without_ai(self):
        self.agent.ai_enabled = False
        chat = self._incoming('Hi')
        self._cron()
        self.assertFalse(self.ai_calls)
        self.assertEqual(len(chat.ticket_ids), 1)
        self.assertIn(chat.ticket_ids.ticket_ref, self._texts()[0])

    def test_human_took_over_chat(self):
        chat = self.env['runodoo.wa.chat']._get_or_create('201001234567')
        chat.reply_text = 'Hi, Ahmed here'
        chat.action_send_reply()
        self.assertFalse(chat.ai_enabled)
        self._incoming('my site is down')
        self._cron()
        self.assertFalse(self.ai_calls)
        self.assertFalse(chat.ticket_ids)

    def test_manual_ticket_from_chat(self):
        chat = self._incoming('Hi')
        chat.ai_enabled = False
        action = chat.action_wa_create_ticket()
        ticket = self.env['runodoo.helpdesk.ticket'].browse(action['res_id'])
        self.assertEqual(ticket.wa_chat_id, chat)
        self.assertFalse(self.ai_calls)


class TestConversation(HelpdeskWaCase):

    def test_customer_messages_go_to_open_ticket(self):
        chat, ticket = self._support_ticket()
        calls = len(self.ai_calls)
        self._incoming('Here is the error: 502')
        self.assertEqual(len(self.ai_calls), calls)  # no AI needed
        last = ticket.message_ids.filtered(lambda m: m.message_type == 'comment')[:1]
        self.assertIn('502', last.body)
        self.assertEqual(last.author_id, ticket.partner_id)
        self.assertEqual(len(self._texts()), 1)  # not echoed back
        self.assertTrue(ticket.wa_last_in_date)

    def test_support_reply_sent_notes_not(self):
        _chat, ticket = self._support_ticket()
        ticket.with_user(self.support).message_post(body='Please send a screenshot', message_type='comment',
                                                    subtype_xmlid='mail.mt_comment')
        ticket.with_user(self.support).message_post(body='internal: customer is on old plan',
                                                    message_type='comment', subtype_xmlid='mail.mt_note')
        self.assertEqual(self._texts()[-1], 'Please send a screenshot')
        self.assertNotIn('internal: customer is on old plan', ' '.join(self._texts()))
        self.assertNotIn('old plan', json.dumps(ticket._wa_public_lines()))
        self.assertTrue(ticket.wa_last_out_date)

    def test_send_error_logged(self):
        _chat, ticket = self._support_ticket()
        with patch(REQUEST, side_effect=lambda *a, **k: type('R', (), {
                'status_code': 503, 'text': '', 'json': lambda s: {}})()):
            ticket.with_user(self.support).message_post(body='Hello', message_type='comment',
                                                        subtype_xmlid='mail.mt_comment')
        self.assertIn('Not sent on WhatsApp', ticket.message_ids[:1].body)

    def test_status_update_and_confirmation(self):
        _chat, ticket = self._support_ticket()
        ticket.stage_id = self.s_progress
        self.assertTrue(ticket.wa_update_pending)
        self.ai_answers.append({'reply': 'We are working on your ticket.'})
        self._cron()
        self.assertEqual(self._texts()[-1], 'We are working on your ticket.')
        self.assertFalse(ticket.wa_update_pending)
        # solved: ask to confirm
        ticket.stage_id = self.s_solved
        self.ai_answers.append({'reply': 'Is everything working now?'})
        self._cron()
        self.assertTrue(ticket.wa_confirm_pending)
        self.assertEqual(self._texts()[-1], 'Is everything working now?')
        # the customer confirms: stays solved
        self.ai_answers.append({'confirmed': True, 'reply': 'Great, thank you!'})
        self._incoming('Yes all good, thanks')
        self._cron()
        self.assertEqual(ticket.stage_id, self.s_solved)
        self.assertFalse(ticket.wa_confirm_pending)
        self.assertEqual(self._texts()[-1], 'Great, thank you!')
        self.assertIn('all good', ticket.message_ids.filtered(lambda m: m.author_id == ticket.partner_id)[0].body)

    def test_not_confirmed_reopens(self):
        _chat, ticket = self._support_ticket()
        ticket.stage_id = self.s_solved
        self.ai_answers.append({'reply': 'Is it solved?'})
        self._cron()
        self.ai_answers.append({'confirmed': False, 'reply': 'We re-opened your ticket.'})
        self._incoming('No, still broken')
        self._cron()
        self.assertFalse(ticket.stage_id.fold)
        self.assertEqual(self._texts()[-1], 'We re-opened your ticket.')
        self.assertFalse(ticket.wa_update_pending)

    def test_reminders(self):
        _chat, ticket = self._support_ticket()
        ticket.stage_id = self.s_waiting
        self._cron()  # waiting stage: no immediate message
        sent = len(self._texts())
        old = fields.Datetime.now() - timedelta(hours=30)
        ticket.write({'date_last_stage_update': old, 'wa_last_out_date': old, 'wa_last_in_date': old})
        self.ai_answers.append({'reply': 'Friendly reminder: we need your answer.'})
        self._cron()
        self.assertEqual(len(self._texts()), sent + 1)
        self.assertEqual(ticket.wa_reminder_count, 1)
        self._cron()  # not due again yet
        self.assertEqual(len(self._texts()), sent + 1)
        # the customer answers: counter reset
        self._incoming('here it is')
        self.assertEqual(ticket.wa_reminder_count, 0)

    def test_take_over_stops_automatic_messages(self):
        chat, ticket = self._support_ticket()
        ticket.action_wa_take_over()
        self.assertFalse(chat.ai_enabled)
        ticket.stage_id = self.s_progress
        self._cron()
        self.assertEqual(len(self._texts()), 1)
        # replies by hand still go out
        ticket.with_user(self.support).message_post(body='On it', message_type='comment',
                                                    subtype_xmlid='mail.mt_comment')
        self.assertEqual(self._texts()[-1], 'On it')

    def test_fallback_texts(self):
        _chat, ticket = self._support_ticket()
        self.agent.ai_enabled = False
        ticket.stage_id = self.s_progress
        self._cron()
        self.assertIn(ticket.ticket_ref, self._texts()[-1])
        self.assertIn(self.s_progress.name, self._texts()[-1])


class FakeOpenAI:
    """Stands in for the ``openai`` package (not installed in the test venv)."""
    calls = []
    answer = ''
    finish_reason = 'stop'

    class APIStatusError(Exception):
        status_code, message = 500, 'boom'

    class AuthenticationError(APIStatusError):
        pass

    class RateLimitError(APIStatusError):
        pass

    class APIConnectionError(Exception):
        pass

    class OpenAI:
        def __init__(self, base_url=None, api_key=None, timeout=None):
            FakeOpenAI.calls.append({'base_url': base_url, 'api_key': api_key})
            self.chat = self
            self.completions = self

        def create(self, **kwargs):
            FakeOpenAI.calls.append(kwargs)
            message = type('M', (), {'content': FakeOpenAI.answer})()
            choice = type('C', (), {'message': message, 'finish_reason': FakeOpenAI.finish_reason})()
            return type('R', (), {'choices': [choice]})()


class TestCompatProvider(TransactionCase):

    def setUp(self):
        super().setUp()
        FakeOpenAI.calls, FakeOpenAI.finish_reason = [], 'stop'
        p = patch.dict('sys.modules', {'openai': FakeOpenAI})
        p.start()
        self.addCleanup(p.stop)
        self.agent = self.env.ref('runodoo_helpdesk_whatsapp.ai_main')
        self.agent.write({'provider': 'openai', 'compat_api_key': 'nv-key', 'ai_enabled': True})
        self.types = self.env['runodoo.helpdesk.ticket.type'].search([])

    def test_classify_via_compat_api(self):
        down = self.env.ref('runodoo_helpdesk.type_env_down')
        FakeOpenAI.answer = ('```json\n{"is_support": true, "ticket_type": "%s", "priority": "3", '
                             '"subject": "Site down", "summary": "Errors.", "reply": "We opened a ticket."}\n```'
                             % down.name)
        data = self.agent._classify([('customer', 'my site is down')], self.types)
        self.assertEqual((data['is_support'], data['ticket_type'], data['priority']), (True, down.name, '3'))
        self.assertEqual(FakeOpenAI.calls[0], {'base_url': 'https://integrate.api.nvidia.com/v1', 'api_key': 'nv-key'})
        req = FakeOpenAI.calls[1]
        self.assertEqual(req['model'], 'nvidia/nemotron-3.5-super-vl-120b-a12b')
        self.assertEqual(req['messages'][0]['role'], 'system')
        self.assertIn('JSON schema', req['messages'][0]['content'])
        self.assertIn('my site is down', req['messages'][1]['content'])
        self.assertEqual(req['extra_body'], {'chat_template_kwargs': {'enable_thinking': True}})

    def test_loose_answers_are_normalized(self):
        FakeOpenAI.answer = 'Sure! {"is_support": "false", "ticket_type": "nonsense", "priority": 2, "reply": null}'
        self.agent.compat_thinking = False
        data = self.agent._classify([('customer', 'hi')], self.types)
        self.assertEqual(data, {'is_support': False, 'ticket_type': 'other', 'priority': '2', 'subject': '',
                                'summary': '', 'reply': ''})
        self.assertNotIn('extra_body', FakeOpenAI.calls[1])

    def test_errors(self):
        FakeOpenAI.answer = 'no json here'
        with self.assertRaisesRegex(UserError, 'JSON'):
            self.agent._classify([('customer', 'hi')], self.types)
        FakeOpenAI.finish_reason = 'content_filter'
        self.assertIsNone(self.agent._classify([('customer', 'hi')], self.types))
        self.agent.compat_api_key = False
        self.assertFalse(self.agent._can_use_ai())
        with patch.dict(config.options, {'ai_compat_api_key': 'from-conf'}):
            self.assertTrue(self.agent._can_use_ai())

    def test_claude_still_selectable(self):
        self.agent.provider = 'anthropic'
        self.agent.api_key = False
        self.assertFalse(self.agent._can_use_ai())  # Claude key, not the OpenAI-compatible one


class TestReadOnly(HelpdeskWaCase):

    def test_read_only_opens_ticket_and_stays_silent(self):
        self.agent.read_only = True
        chat, ticket = self._support_ticket()
        self.assertEqual((ticket.team_id, ticket.ticket_type_id), (self.t_down.team_id, self.t_down))
        self.assertFalse(self._texts())  # no acknowledgement
        # greeting: no reply
        self.ai_answers.append({'is_support': False, 'ticket_type': 'other', 'priority': '0', 'subject': '',
                                'summary': '', 'reply': 'Hello!'})
        self._incoming('Hi', number='201002222222')
        self._cron()
        self.assertFalse(self._texts())
        # stage changes and reminders: nothing sent, no AI call
        calls = len(self.ai_calls)
        ticket.stage_id = self.s_solved
        self._cron()
        self.assertFalse(self._texts())
        self.assertEqual(len(self.ai_calls), calls)
        self.assertFalse(ticket.wa_update_pending)
        # the support team's own replies still go out
        ticket.with_user(self.support).message_post(body='Fixed, please check', message_type='comment',
                                                    subtype_xmlid='mail.mt_comment')
        self.assertEqual(self._texts(), ['Fixed, please check'])
