from markupsafe import Markup, escape

from odoo import api, fields, models

from .wa_gateway import WA_STATES, gateway_config, mask


class WaAccount(models.Model):
    """The env's WhatsApp number on the shared gateway (one record, ``account_main``)."""
    _name = 'runodoo.wa.account'
    _description = 'WhatsApp Connection'
    _inherit = ['mail.thread']

    name = fields.Char(required=True, default='WhatsApp')
    state = fields.Selection(WA_STATES, 'Status', default='unknown', readonly=True, copy=False, tracking=True)
    state_date = fields.Datetime('Status checked', readonly=True, copy=False)
    alert_user_ids = fields.Many2many(
        'res.users', string='Alert when disconnected', domain=[('share', '=', False)],
        help='These users get a notification when the number is disconnected from the gateway.')
    gateway_available = fields.Boolean(compute='_compute_gateway_info')
    gateway_url = fields.Char('Gateway URL', compute='_compute_gateway_info')
    gateway_token_masked = fields.Char('Gateway token', compute='_compute_gateway_info')
    webhook_path = fields.Char('Webhook path', compute='_compute_gateway_info')

    def _compute_gateway_info(self):
        conf = gateway_config()
        for acc in self:
            acc.gateway_available = bool(conf['url'] and conf['token'])
            acc.gateway_url = conf['url']
            acc.gateway_token_masked = mask(conf['token'])
            acc.webhook_path = conf['webhook_path'] if conf['webhook_secret'] else ''

    @api.model
    def _get(self):
        account = self.env.ref('runodoo_wa_gateway.account_main', raise_if_not_found=False)
        return (account or self.search([], limit=1)).sudo()

    def _set_state(self, state):
        """Store a new connection state; alert users when the number gets disconnected."""
        for acc in self.sudo():
            previous = acc.state
            acc.write({'state': state, 'state_date': fields.Datetime.now()})
            if state == 'close' and previous != 'close':
                acc._alert_disconnected()

    def _alert_disconnected(self):
        self.ensure_one()
        users = self.alert_user_ids or self.env.ref('runodoo_wa_gateway.group_wa_manager').user_ids
        partners = users.filtered(lambda u: u.active and not u.share and u.id != 1).partner_id
        if partners:
            msg = self.env._('WhatsApp was disconnected from the gateway. Open WhatsApp > Connection and press '
                             'Connect to scan the QR code again.')
            self.message_notify(partner_ids=partners.ids, subject=self.env._('WhatsApp disconnected'),
                                body=Markup('<p>%s</p>') % escape(msg))

    # ------------------------------------------------------------------
    # buttons
    # ------------------------------------------------------------------
    def action_connect(self):
        self.ensure_one()
        state, qr = self.env['runodoo.wa.gateway'].get_qr()
        self._set_state(state)
        wiz = self.env['runodoo.wa.connect.wizard'].create({
            'account_id': self.id, 'state': state, 'qr_data_uri': qr if state != 'open' else False})
        return {'type': 'ir.actions.act_window', 'res_model': wiz._name, 'res_id': wiz.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'name': self.env._('Connect WhatsApp')}

    def action_check(self):
        self.ensure_one()
        state = self.env['runodoo.wa.gateway'].get_state()
        self._set_state(state)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success' if state == 'open' else 'warning', 'sticky': False,
            'message': self.env._('WhatsApp status: %s', dict(WA_STATES)[state]),
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def action_logout(self):
        self.ensure_one()
        self.env['runodoo.wa.gateway'].logout()
        self.sudo().write({'state': 'close', 'state_date': fields.Datetime.now()})
        return True

    @api.model
    def action_open(self):
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self._get().id,
                'view_mode': 'form', 'views': [(False, 'form')], 'name': self.env._('WhatsApp Connection')}


class WaConnectWizard(models.TransientModel):
    _name = 'runodoo.wa.connect.wizard'
    _description = 'Connect WhatsApp'

    account_id = fields.Many2one('runodoo.wa.account', required=True, ondelete='cascade')
    state = fields.Selection(WA_STATES, readonly=True)
    qr_data_uri = fields.Text(readonly=True)
    qr_html = fields.Html(compute='_compute_qr_html', sanitize=False)

    @api.depends('qr_data_uri')
    def _compute_qr_html(self):
        for wiz in self:
            uri = wiz.qr_data_uri or ''
            wiz.qr_html = Markup('<img src="%s" alt="QR" style="width:280px;height:280px"/>') % uri \
                if uri.startswith('data:image/') else False

    def action_refresh(self):
        return self.account_id.action_connect()
