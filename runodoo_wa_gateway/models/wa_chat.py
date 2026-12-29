import base64
import binascii
import logging
from datetime import datetime, timezone

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain

from .wa_gateway import normalize_number, same_number

_logger = logging.getLogger(__name__)

MESSAGE_KINDS = [
    ('text', 'Text'), ('image', 'Image'), ('video', 'Video'), ('audio', 'Audio'), ('document', 'Document'),
    ('sticker', 'Sticker'), ('location', 'Location'), ('button', 'Button'), ('other', 'Other'),
]


class WaChat(models.Model):
    """One WhatsApp conversation = one phone number."""
    _name = 'runodoo.wa.chat'
    _description = 'WhatsApp Chat'
    _order = 'last_message_date desc, id desc'

    name = fields.Char('Contact name')
    number = fields.Char('WhatsApp number', required=True, index=True,
                         help='International format, digits only (e.g. 201001234567).')
    partner_id = fields.Many2one('res.partner', 'Contact', index=True)
    message_ids = fields.One2many('runodoo.wa.message', 'chat_id', 'Messages')
    message_count = fields.Integer(compute='_compute_message_count')
    last_message_date = fields.Datetime('Last message', readonly=True, index=True)
    last_message_preview = fields.Char('Last text', readonly=True)
    last_incoming_date = fields.Datetime('Last customer message', readonly=True)
    reply_text = fields.Text('Reply')

    _number_uniq = models.Constraint('UNIQUE(number)', 'There is already a chat for this number.')

    @api.depends('name', 'number')
    def _compute_display_name(self):
        for chat in self:
            chat.display_name = f'{chat.name} (+{chat.number})' if chat.name else f'+{chat.number}'

    def _compute_message_count(self):
        data = dict(self.env['runodoo.wa.message']._read_group(
            [('chat_id', 'in', self.ids)], ['chat_id'], ['__count']))
        for chat in self:
            chat.message_count = data.get(chat, 0)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals['number'] = normalize_number(vals.get('number'))
        return super().create(vals_list)

    # ------------------------------------------------------------------
    # contacts
    # ------------------------------------------------------------------
    @api.model
    def _find_partner(self, number):
        number = normalize_number(number)
        if len(number) < 6:
            return self.env['res.partner']
        self.env['res.partner'].flush_model(['phone', 'active'])
        self.env.cr.execute(r"""
            SELECT id FROM res_partner
             WHERE active AND phone IS NOT NULL AND regexp_replace(phone, '\D', '', 'g') LIKE %s
             ORDER BY id LIMIT 20""", ['%' + number[-9:]])
        candidates = self.env['res.partner'].sudo().browse([r[0] for r in self.env.cr.fetchall()])
        return candidates.filtered(lambda p: same_number(p.phone, number))[:1]

    def _get_or_create_partner(self):
        """Contact of the chat: existing one by phone, else a new contact (never shared with others)."""
        self.ensure_one()
        if not self.partner_id:
            partner = self._find_partner(self.number) or self.env['res.partner'].sudo().create({
                'name': self.name or f'+{self.number}', 'phone': f'+{self.number}'})
            self.sudo().partner_id = partner
        return self.partner_id

    @api.model
    def _get_or_create(self, number, name=None):
        number = normalize_number(number)
        chat = self.sudo().search([('number', '=', number)], limit=1)
        if not chat:
            chat = self.sudo().create({'number': number, 'name': name or False,
                                       'partner_id': self._find_partner(number).id or False})
        elif name and not chat.name:
            chat.name = name
        return chat

    # ------------------------------------------------------------------
    # inbound
    # ------------------------------------------------------------------
    @api.model
    def _wa_receive(self, values):
        """Store one incoming message. ``values``: number, wa_id, name, kind, body, timestamp, attachment
        (``{name, mimetype, datas}``). Returns the new message, or an empty recordset for a duplicate."""
        Message = self.env['runodoo.wa.message'].sudo()
        if values.get('wa_id') and Message.search_count([('wa_id', '=', values['wa_id'])], limit=1):
            return Message  # Evolution may deliver an event twice
        chat = self._get_or_create(values['number'], values.get('name'))
        date = fields.Datetime.now()
        if values.get('timestamp'):
            try:
                date = datetime.fromtimestamp(int(values['timestamp']), timezone.utc).replace(tzinfo=None)
            except (TypeError, ValueError, OverflowError):
                pass
        msg = Message.create({
            'chat_id': chat.id, 'direction': 'in', 'kind': values.get('kind') or 'text',
            'body': values.get('body') or '', 'wa_id': values.get('wa_id') or False, 'date': date,
            'author_id': chat.partner_id.id or False, 'state': 'received'})
        att = values.get('attachment')
        raw = None
        if att and att.get('datas'):
            try:
                raw = base64.b64decode(att['datas'])
            except (binascii.Error, ValueError):
                _logger.warning('WhatsApp media %s: bad base64, dropped', values.get('wa_id'))
        if raw:
            msg.attachment_ids = self.env['ir.attachment'].sudo().create({
                'name': att.get('name') or 'file', 'mimetype': att.get('mimetype'), 'raw': raw,
                'res_model': Message._name, 'res_id': msg.id})
        chat.write({'last_message_date': date, 'last_incoming_date': date,
                    'last_message_preview': (msg.body or msg.kind)[:80]})
        chat._wa_on_message(msg)
        return msg

    def _wa_on_message(self, message):
        """Hook for other modules: ``message`` (runodoo.wa.message, direction 'in') was just stored."""
        return True

    # ------------------------------------------------------------------
    # outbound
    # ------------------------------------------------------------------
    def _wa_send(self, text='', attachments=None, author=None, raise_error=True):
        """Send text and/or attachments to this chat. Returns the created messages (state sent / error)."""
        self.ensure_one()
        Gateway = self.env['runodoo.wa.gateway']
        Message = self.env['runodoo.wa.message'].sudo()
        author = author or self.env.user.partner_id
        jobs = []
        if text and text.strip():
            jobs.append(('text', text.strip(), None))
        for att in attachments or []:
            main = (att.mimetype or '').split('/')[0]
            jobs.append((main if main in ('image', 'video', 'audio') else 'document', '', att))
        messages = Message
        for kind, body, att in jobs:
            vals = {'chat_id': self.id, 'direction': 'out', 'kind': kind, 'body': body or (att.name if att else ''),
                    'author_id': author.id, 'date': fields.Datetime.now()}
            try:
                if att:
                    wa_id = Gateway.send_media(self.number, base64.b64encode(att.sudo().raw or b''), att.mimetype,
                                               att.name)
                else:
                    wa_id = Gateway.send_text(self.number, body)
                vals.update(state='sent', wa_id=wa_id or False)
            except UserError as e:
                if raise_error:
                    raise
                _logger.warning('WhatsApp to chat %s not sent: %s', self.id, e)
                vals.update(state='error', error=str(e))
            msg = Message.create(vals)
            if att:
                msg.attachment_ids = att.sudo().copy({'res_model': Message._name, 'res_id': msg.id})
            messages |= msg
        if messages:
            self.sudo().write({'last_message_date': fields.Datetime.now(),
                               'last_message_preview': (messages[-1].body or messages[-1].kind)[:80]})
        return messages

    def action_send_reply(self):
        for chat in self:
            if not (chat.reply_text or '').strip():
                raise UserError(self.env._('Write a reply first.'))
            chat._wa_send(chat.reply_text)
            chat.reply_text = False
        return True

    def action_open_partner(self):
        self.ensure_one()
        self._get_or_create_partner()
        return {'type': 'ir.actions.act_window', 'res_model': 'res.partner', 'res_id': self.partner_id.id,
                'view_mode': 'form', 'views': [(False, 'form')]}

    def _messages_since(self, date=None, limit=30):
        """Last ``limit`` messages (oldest first), only those after ``date`` when given."""
        self.ensure_one()
        domain = Domain('chat_id', '=', self.id)
        if date:
            domain &= Domain('date', '>', date)
        return self.env['runodoo.wa.message'].sudo().search(domain, order='date desc, id desc',
                                                            limit=limit).sorted(lambda m: (m.date, m.id))


class WaMessage(models.Model):
    _name = 'runodoo.wa.message'
    _description = 'WhatsApp Message'
    _order = 'date desc, id desc'
    _rec_name = 'body'

    chat_id = fields.Many2one('runodoo.wa.chat', required=True, ondelete='cascade', index=True)
    direction = fields.Selection([('in', 'Received'), ('out', 'Sent')], required=True)
    kind = fields.Selection(MESSAGE_KINDS, default='text', required=True)
    body = fields.Text()
    date = fields.Datetime(default=fields.Datetime.now, required=True, index=True)
    wa_id = fields.Char('WhatsApp id', index=True, copy=False)
    author_id = fields.Many2one('res.partner', 'Author')
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')
    state = fields.Selection([('received', 'Received'), ('sent', 'Sent'), ('error', 'Not sent')],
                             default='received', required=True)
    error = fields.Char()

    def _as_text(self):
        """One line per message for transcripts and AI prompts."""
        lines = []
        for msg in self:
            text = msg.body or ''
            if msg.kind != 'text':
                names = ', '.join(msg.attachment_ids.mapped('name'))
                text = f"[{msg.kind}{': ' + names if names else ''}] {text}".strip()
            lines.append(text)
        return lines
