import logging
from datetime import timedelta

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain

from .helpdesk_ai import FALLBACK_TEXTS, PRIORITIES

_logger = logging.getLogger(__name__)


class WaChat(models.Model):
    _inherit = 'runodoo.wa.chat'

    ticket_ids = fields.One2many('runodoo.helpdesk.ticket', 'wa_chat_id', 'Tickets')
    ticket_count = fields.Integer(compute='_compute_ticket_count')
    ai_enabled = fields.Boolean(
        'Assistant on', default=True,
        help='Off: a human handles this chat; the assistant opens no ticket and sends nothing by itself.')
    ai_pending = fields.Boolean('Waiting for the assistant', readonly=True, copy=False)
    ai_last_message_id = fields.Integer(readonly=True, copy=False,
                                        help='Last incoming message already handled.')
    ai_window_message_id = fields.Integer(readonly=True, copy=False,
                                          help='Messages up to this one belong to an earlier ticket.')
    ai_last_decision = fields.Selection([('ticket', 'Ticket opened'), ('not_support', 'Not a support request'),
                                         ('error', 'AI error')], 'Assistant decision', readonly=True, copy=False)
    ai_last_error = fields.Char('Assistant error', readonly=True, copy=False)

    def _compute_ticket_count(self):
        data = dict(self.env['runodoo.helpdesk.ticket'].with_context(active_test=False)._read_group(
            [('wa_chat_id', 'in', self.ids)], ['wa_chat_id'], ['__count']))
        for chat in self:
            chat.ticket_count = data.get(chat, 0)

    # ------------------------------------------------------------------
    @api.model
    def _wa_trigger_cron(self):
        cron = self.env.ref('runodoo_helpdesk_whatsapp.cron_wa_helpdesk', raise_if_not_found=False)
        if cron:
            cron.sudo()._trigger()

    def _wa_open_ticket(self):
        self.ensure_one()
        return self.env['runodoo.helpdesk.ticket'].sudo().search(
            [('wa_chat_id', '=', self.id), ('stage_id.fold', '=', False)], order='id desc', limit=1)

    def _wa_confirm_ticket(self, agent):
        self.ensure_one()
        days = agent.confirm_days if agent else 7
        return self.env['runodoo.helpdesk.ticket'].sudo().search([
            ('wa_chat_id', '=', self.id), ('wa_confirm_pending', '=', True), ('stage_id.fold', '=', True),
            ('close_date', '>=', fields.Datetime.now() - timedelta(days=days))], order='id desc', limit=1)

    def _wa_on_message(self, message):
        res = super()._wa_on_message(message)
        ticket = self._wa_open_ticket()
        if ticket:  # no AI needed: the conversation goes on in the ticket
            ticket._wa_post_incoming(message)
            self.sudo().ai_last_message_id = message.id
        else:
            self.sudo().ai_pending = True
            self._wa_trigger_cron()
        return res

    def action_send_reply(self):
        res = super().action_send_reply()
        self.sudo().write({'ai_enabled': False})  # a human answers: the assistant steps back
        return res

    # ------------------------------------------------------------------
    # assistant
    # ------------------------------------------------------------------
    @api.model
    def _cron_wa_helpdesk(self):
        agent = self.env['runodoo.helpdesk.wa.ai']._get()
        for chat in self.sudo().search([('ai_pending', '=', True)], limit=100):
            try:
                with self.env.cr.savepoint():
                    chat._wa_ai_process(agent)
            except Exception as e:
                _logger.exception('Helpdesk WhatsApp assistant failed on chat %s', chat.id)
                chat.write({'ai_pending': False, 'ai_last_decision': 'error', 'ai_last_error': str(e)[:200]})
        self.env['runodoo.helpdesk.ticket'].sudo()._wa_cron_followups(agent)

    def _wa_lines(self, messages, agent):
        agent_partner = agent.partner_id if agent else self.env['res.partner']
        lines = []
        for msg, text in zip(messages, messages._as_text()):
            role = 'customer' if msg.direction == 'in' else \
                'assistant' if agent_partner and msg.author_id == agent_partner else 'support'
            lines.append((role, text))
        return lines

    def _wa_ai_process(self, agent):
        self.ensure_one()
        self.ai_pending = False
        Message = self.env['runodoo.wa.message'].sudo()
        pending = Message.search([('chat_id', '=', self.id), ('direction', '=', 'in'),
                                  ('id', '>', self.ai_last_message_id)], order='id')
        if not pending:
            return
        last_id = max(pending.ids)
        ticket = self._wa_open_ticket()
        if ticket:
            ticket._wa_post_incoming(pending)
        elif confirm := self._wa_confirm_ticket(agent):
            self._wa_handle_confirmation(agent, confirm, pending)
        elif self.ai_enabled:
            self._wa_classify(agent)
        self.ai_last_message_id = last_id

    def _wa_handle_confirmation(self, agent, ticket, pending):
        """The customer answered "is it solved?": keep it solved, or let the answer re-open it."""
        confirmed, reply = False, ''
        if agent and agent._can_use_ai() and ticket.wa_auto and self.ai_enabled:
            lines = ticket._wa_public_lines() + self._wa_lines(pending, agent)
            try:
                data = agent._confirm(ticket, lines)
            except UserError as e:
                _logger.warning('Helpdesk WA AI (confirm, ticket %s) failed: %s', ticket.id, e)
                data = None
            if data:
                confirmed, reply = bool(data.get('confirmed')), data.get('reply') or ''
        ticket.wa_confirm_pending = False
        ticket._wa_post_incoming(pending, keep_stage=confirmed)
        if reply:
            ticket._wa_post_assistant(reply)
            ticket.wa_update_pending = False  # the reply already says it was re-opened

    def _wa_classify(self, agent):
        """No open ticket: ask the AI whether the chat is a support request; open a ticket if so."""
        self.ensure_one()
        since = fields.Datetime.now() - timedelta(hours=(agent.history_hours if agent else 48) or 48)
        window = self.env['runodoo.wa.message'].sudo().search(
            Domain('chat_id', '=', self.id) & Domain('id', '>', self.ai_window_message_id) & Domain('date', '>=', since),
            order='id desc', limit=20).sorted('id')
        types = self.env['runodoo.helpdesk.ticket.type'].sudo().search([])
        data = None
        if agent and agent._can_use_ai():
            try:
                data = agent._classify(self._wa_lines(window, agent), types)
                self.ai_last_error = False
            except UserError as e:  # open the ticket anyway: a request must not get lost
                _logger.warning('Helpdesk WA AI (classify, chat %s) failed: %s', self.id, e)
                self.ai_last_error = str(e)[:200]
        if data and not data.get('is_support'):
            if (data.get('reply') or '').strip() and not agent.read_only:
                self._wa_send(data['reply'].strip(), author=agent._get_partner(), raise_error=False)
            self.write({'ai_last_decision': 'not_support'})
            return self.env['runodoo.helpdesk.ticket']
        return self._wa_create_ticket(agent, window, types, data or {})

    def _wa_create_ticket(self, agent, window, types, data):
        self.ensure_one()
        partner = self._get_or_create_partner()
        ttype = types.filtered(lambda t: t.name == data.get('ticket_type'))[:1]
        team = ttype.team_id or (agent._default_team() if agent else self.env['runodoo.helpdesk.team']) \
            or self.env['runodoo.helpdesk.team'].sudo().search([], limit=1)
        lines = self._wa_lines(window, agent)
        transcript = Markup('').join(
            Markup('<li><b>%s:</b> %s</li>') % (role, text) for role, text in lines if text)
        description = Markup('')
        if data.get('summary'):
            description += Markup('<p>%s</p>') % data['summary']
        description += Markup('<p><b>%s</b></p><ul>%s</ul>') % (self.env._('WhatsApp chat'), transcript)
        ticket = self.env['runodoo.helpdesk.ticket'].sudo().create({
            'name': (data.get('subject') or '').strip() or self.env._('WhatsApp from %s', self.display_name),
            'channel': 'whatsapp', 'partner_id': partner.id, 'partner_phone': f'+{self.number}',
            'team_id': team.id or False, 'ticket_type_id': ttype.id or False,
            'priority': data.get('priority') if data.get('priority') in PRIORITIES else '0',
            'description': description, 'wa_chat_id': self.id,
        })
        attachments = [(att.name, att.raw) for att in window.attachment_ids.sudo() if att.raw]
        if attachments:
            ticket.with_context(wa_incoming=True).message_post(
                body=Markup('<p>%s</p>') % escape(self.env._('Files sent on WhatsApp')), attachments=attachments,
                message_type='comment', subtype_xmlid='mail.mt_note')
        ack = (data.get('reply') or '').strip() or FALLBACK_TEXTS['ack']
        ticket._wa_post_assistant(f"{ack}\n{self.env._('Ticket number: %s', ticket.ticket_ref)}")
        last = self.env['runodoo.wa.message'].sudo().search([('chat_id', '=', self.id)], order='id desc', limit=1)
        self.write({'ai_window_message_id': last.id, 'ai_last_decision': 'ticket'})
        return ticket

    # ------------------------------------------------------------------
    # buttons
    # ------------------------------------------------------------------
    def action_wa_create_ticket(self):
        """By hand: open a ticket from the recent chat, without the AI."""
        self.ensure_one()
        ticket = self._wa_open_ticket()
        if not ticket:
            agent = self.env['runodoo.helpdesk.wa.ai']._get()
            window = self.env['runodoo.wa.message'].sudo().search(
                [('chat_id', '=', self.id), ('id', '>', self.ai_window_message_id)], order='id desc', limit=20)
            ticket = self._wa_create_ticket(agent, window.sorted('id'),
                                            self.env['runodoo.helpdesk.ticket.type'].sudo().search([]), {})
        return self.action_view_tickets(ticket)

    def action_view_tickets(self, ticket=None):
        self.ensure_one()
        if ticket:
            return {'type': 'ir.actions.act_window', 'res_model': ticket._name, 'res_id': ticket.id,
                    'view_mode': 'form', 'views': [(False, 'form')]}
        action = self.env['ir.actions.act_window']._for_xml_id('runodoo_helpdesk.action_ticket_all')
        action['domain'] = [('wa_chat_id', '=', self.id)]
        action['context'] = {'active_test': False}
        return action

    def action_ai_toggle(self):
        for chat in self:
            chat.ai_enabled = not chat.ai_enabled
