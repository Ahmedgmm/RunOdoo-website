import logging
from datetime import timedelta

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.tools import html2plaintext, plaintext2html

from odoo.addons.runodoo_helpdesk.models.helpdesk_ticket import HelpdeskTicket as HelpdeskTicketBase

_logger = logging.getLogger(__name__)


class HelpdeskTicket(models.Model):
    _inherit = 'runodoo.helpdesk.ticket'

    wa_chat_id = fields.Many2one('runodoo.wa.chat', 'WhatsApp chat', index='btree_not_null', tracking=True,
                                 copy=False, help='Public replies in the chatter are sent to this chat.')
    wa_auto = fields.Boolean(
        'Automatic WhatsApp messages', default=True, copy=False, tracking=True,
        help='Status updates, reminders and the solved confirmation are sent automatically. '
             'Turn off to take over by hand (replies in the chatter are still sent).')
    wa_last_in_date = fields.Datetime('Last WhatsApp from the customer', readonly=True, copy=False)
    wa_last_out_date = fields.Datetime('Last WhatsApp to the customer', readonly=True, copy=False)
    wa_update_pending = fields.Boolean(readonly=True, copy=False)
    wa_reminder_count = fields.Integer('Reminders sent', readonly=True, copy=False)
    wa_last_reminder_date = fields.Datetime(readonly=True, copy=False)
    wa_confirm_pending = fields.Boolean('Waiting for the confirmation', readonly=True, copy=False)

    # ------------------------------------------------------------------
    def write(self, vals):
        res = super().write(vals)
        if 'stage_id' in vals:
            tickets = self.filtered(lambda t: t.wa_chat_id)
            if tickets:
                super(HelpdeskTicket, tickets).write({
                    'wa_update_pending': True, 'wa_reminder_count': 0, 'wa_confirm_pending': False})
                self.env['runodoo.wa.chat']._wa_trigger_cron()
        return res

    def _message_post_after_hook(self, message):
        if self.env.context.get('wa_keep_stage'):
            # the customer confirmed a solved ticket: skip runodoo_helpdesk's re-open rule
            res = super(HelpdeskTicketBase, self)._message_post_after_hook(message)
        else:
            res = super()._message_post_after_hook(message)
        if not self.env.context.get('wa_incoming') and message.message_type == 'comment' \
                and message.subtype_id == self.env.ref('mail.mt_comment'):
            for ticket in self.filtered('wa_chat_id'):
                if message.author_id and message.author_id in (ticket.partner_id | ticket.wa_chat_id.partner_id):
                    continue  # the customer's own words (e.g. typed on the portal)
                ticket._wa_forward(message)
        return res

    def _wa_forward(self, message):
        """Send a public chatter message to the ticket's WhatsApp chat."""
        self.ensure_one()
        text = html2plaintext(message.body or '').strip()
        sent = self.wa_chat_id._wa_send(text, message.attachment_ids, author=message.author_id, raise_error=False)
        errors = sent.filtered(lambda m: m.state == 'error')
        if sent - errors:
            self.sudo().wa_last_out_date = fields.Datetime.now()
        if errors:
            self.with_context(wa_incoming=True).sudo().message_post(
                body=Markup('<p>%s</p>') % escape(self.env._('Not sent on WhatsApp: %s', errors[0].error)),
                message_type='comment', subtype_xmlid='mail.mt_note')
        return sent

    # ------------------------------------------------------------------
    # inbound
    # ------------------------------------------------------------------
    def _wa_post_incoming(self, messages, keep_stage=False):
        """Post WhatsApp messages of the customer in the chatter (as the customer)."""
        self.ensure_one()
        author = self.wa_chat_id._get_or_create_partner()
        ticket = self.sudo().with_context(wa_incoming=True, wa_keep_stage=keep_stage, mail_create_nosubscribe=True)
        for msg in messages:
            attachments = [(att.name, att.raw) for att in msg.attachment_ids.sudo() if att.raw]
            body = msg.body or ('' if attachments else f'[{msg.kind}]')
            ticket.message_post(body=plaintext2html(body) if body else '', author_id=author.id,
                                message_type='comment', subtype_xmlid='mail.mt_comment', attachments=attachments)
        self.sudo().write({'wa_last_in_date': fields.Datetime.now(), 'wa_reminder_count': 0})

    def _wa_post_assistant(self, text):
        """Public message from the assistant; the chatter hook sends it on WhatsApp."""
        self.ensure_one()
        if not (text or '').strip():
            return
        agent = self.env['runodoo.helpdesk.wa.ai']._get()
        if agent and agent.read_only:
            return  # the assistant never writes to the customer
        author = agent._get_partner() if agent else self.env.ref('base.partner_root')
        self.sudo().message_post(body=plaintext2html(text.strip()), author_id=author.id,
                                 message_type='comment', subtype_xmlid='mail.mt_comment')

    def _wa_public_lines(self, limit=12):
        """This ticket's public conversation for the AI (never internal notes)."""
        self.ensure_one()
        comment = self.env.ref('mail.mt_comment')
        messages = self.env['mail.message'].sudo().search([
            ('model', '=', self._name), ('res_id', '=', self.id),
            ('message_type', 'in', ('comment', 'email')), ('subtype_id', '=', comment.id)],
            order='id desc', limit=limit)
        customer = self.partner_id | self.wa_chat_id.partner_id
        agent_partner = self.env['runodoo.helpdesk.wa.ai']._get().partner_id
        lines = []
        for msg in reversed(messages):
            role = 'customer' if msg.author_id in customer else \
                'assistant' if agent_partner and msg.author_id == agent_partner else 'support'
            lines.append((role, html2plaintext(msg.body or '').strip()))
        return lines

    # ------------------------------------------------------------------
    # follow-up
    # ------------------------------------------------------------------
    def _wa_send_update(self, agent):
        """A stage change was not announced yet: status update / confirmation question."""
        self.ensure_one()
        self.wa_update_pending = False
        kind = self.stage_id.wa_message
        if not self.wa_auto or kind in ('none', 'waiting') or not agent:
            return
        if kind == 'status' and not agent.status_updates:
            return
        self._wa_post_assistant(agent._update_text(kind, self, self._wa_public_lines()))
        if kind == 'confirm':
            self.wa_confirm_pending = True

    def _wa_due_for_reminder(self, agent, now):
        self.ensure_one()
        if self.stage_id.wa_message != 'waiting' or not self.wa_auto or self.wa_reminder_count >= agent.reminder_max:
            return False
        dates = [d for d in (self.date_last_stage_update, self.wa_last_out_date, self.wa_last_in_date,
                             self.wa_last_reminder_date) if d]
        last = max(dates) if dates else now
        return last <= now - timedelta(hours=agent.reminder_hours)

    def _wa_send_reminder(self, agent):
        self.ensure_one()
        self._wa_post_assistant(agent._update_text('waiting', self, self._wa_public_lines()))
        self.write({'wa_reminder_count': self.wa_reminder_count + 1,
                    'wa_last_reminder_date': fields.Datetime.now()})

    @api.model
    def _wa_cron_followups(self, agent):
        now = fields.Datetime.now()
        if agent and agent.read_only:  # no status updates / reminders / confirmations (and no AI calls for them)
            self.search([('wa_update_pending', '=', True)]).write({'wa_update_pending': False})
            return
        for ticket in self.search([('wa_update_pending', '=', True), ('wa_chat_id', '!=', False)], limit=200):
            ticket._wa_safe(ticket._wa_send_update, agent)
        if not agent or agent.reminder_max <= 0 or not agent._in_work_hours():
            return
        waiting = self.search([('wa_chat_id', '!=', False), ('wa_auto', '=', True),
                               ('stage_id.wa_message', '=', 'waiting'),
                               ('wa_reminder_count', '<', agent.reminder_max)], limit=200)
        for ticket in waiting.filtered(lambda t: t._wa_due_for_reminder(agent, now)):
            ticket._wa_safe(ticket._wa_send_reminder, agent)

    def _wa_safe(self, method, *args):
        try:
            with self.env.cr.savepoint():
                method(*args)
        except Exception:
            _logger.exception('Helpdesk WhatsApp follow-up failed on ticket %s', self.id)

    # ------------------------------------------------------------------
    # buttons
    # ------------------------------------------------------------------
    def action_wa_take_over(self):
        self.write({'wa_auto': False})
        if self.wa_chat_id:
            self.wa_chat_id.sudo().ai_enabled = False

    def action_wa_give_back(self):
        self.write({'wa_auto': True})
        if self.wa_chat_id:
            self.wa_chat_id.sudo().ai_enabled = True

    def action_open_wa_chat(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'runodoo.wa.chat', 'res_id': self.wa_chat_id.id,
                'view_mode': 'form', 'views': [(False, 'form')]}
