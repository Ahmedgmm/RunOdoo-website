from odoo import api, fields, models
from odoo.fields import Domain

PRIORITIES = [
    ('0', 'Low priority'),
    ('1', 'Medium priority'),
    ('2', 'High priority'),
    ('3', 'Urgent'),
]


class HelpdeskTicket(models.Model):
    _name = 'runodoo.helpdesk.ticket'
    _description = 'Helpdesk Ticket'
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, id desc'
    _primary_email = 'partner_email'
    _mail_post_access = 'read'

    def _default_team_id(self):
        team_id = self.env.context.get('default_team_id')
        if team_id:
            return team_id
        team = self.env['runodoo.helpdesk.team'].search([('member_ids', 'in', self.env.uid)], limit=1)
        return team or self.env['runodoo.helpdesk.team'].search([], limit=1)

    @api.model
    def _read_group_stage_ids(self, stages, domain):
        team_id = self.env.context.get('default_team_id')
        search_domain = Domain('id', 'in', stages.ids)
        if team_id:
            search_domain |= Domain('team_ids', '=', team_id)
        return stages.search(search_domain, order=stages._order)

    name = fields.Char('Subject', required=True, index='trigram', tracking=True)
    ticket_ref = fields.Char('Ticket number', readonly=True, copy=False, index=True)
    active = fields.Boolean(default=True)
    description = fields.Html(sanitize_style=True)
    team_id = fields.Many2one(
        'runodoo.helpdesk.team', 'Team', default=_default_team_id, index=True, tracking=True, ondelete='restrict')
    company_id = fields.Many2one(related='team_id.company_id', store=True, readonly=True)
    user_id = fields.Many2one(
        'res.users', 'Assigned to', tracking=True, index=True,
        domain="[('share', '=', False), ('id', 'in', team_member_ids)]")
    team_member_ids = fields.Many2many(related='team_id.member_ids', string='Team members')
    stage_id = fields.Many2one(
        'runodoo.helpdesk.stage', 'Stage', compute='_compute_stage_id', store=True, readonly=False,
        index=True, tracking=True, copy=False, ondelete='restrict', group_expand='_read_group_stage_ids',
        domain="[('team_ids', '=', team_id)]")
    fold = fields.Boolean(related='stage_id.fold')
    priority = fields.Selection(PRIORITIES, default='0', index=True, tracking=True)
    kanban_state = fields.Selection([
        ('normal', 'Grey'), ('done', 'Green'), ('blocked', 'Red')], 'Status', default='normal', required=True,
        copy=False)
    kanban_state_label = fields.Char('Status label', compute='_compute_kanban_state_label')
    legend_blocked = fields.Char(related='stage_id.legend_blocked')
    legend_done = fields.Char(related='stage_id.legend_done')
    legend_normal = fields.Char(related='stage_id.legend_normal')
    tag_ids = fields.Many2many('runodoo.helpdesk.tag', string='Tags')
    ticket_type_id = fields.Many2one('runodoo.helpdesk.ticket.type', 'Type', tracking=True)
    color = fields.Integer('Color')

    partner_id = fields.Many2one('res.partner', 'Customer', tracking=True, index=True)
    commercial_partner_id = fields.Many2one(related='partner_id.commercial_partner_id', store=True)
    partner_name = fields.Char('Customer name', compute='_compute_partner_info', store=True, readonly=False)
    partner_email = fields.Char('Customer e-mail', compute='_compute_partner_info', store=True, readonly=False)
    partner_phone = fields.Char('Customer phone', compute='_compute_partner_info', store=True, readonly=False)
    partner_ticket_count = fields.Integer('Customer tickets', compute='_compute_partner_ticket_count')
    channel = fields.Selection([
        ('internal', 'Internal'),
        ('portal', 'Website'),
        ('email', 'E-mail'),
        ('whatsapp', 'WhatsApp'),
        ('panel', 'Control panel'),
    ], default='internal', required=True, tracking=True)

    assign_date = fields.Datetime('First assignment', readonly=True, copy=False)
    date_last_stage_update = fields.Datetime('Last stage update', readonly=True, copy=False,
                                             default=fields.Datetime.now)
    close_date = fields.Datetime('Closed on', readonly=True, copy=False)
    assign_hours = fields.Float('Hours to assign', compute='_compute_hours', store=True, aggregator='avg')
    close_hours = fields.Float('Hours to close', compute='_compute_hours', store=True, aggregator='avg')
    open_hours = fields.Integer('Open for (hours)', compute='_compute_open_hours')

    @api.depends('team_id')
    def _compute_stage_id(self):
        for ticket in self:
            if not ticket.team_id:
                ticket.stage_id = False
            elif not ticket.stage_id or ticket.stage_id not in ticket.team_id.stage_ids:
                ticket.stage_id = ticket.team_id.stage_ids[:1]

    @api.depends('stage_id', 'kanban_state')
    def _compute_kanban_state_label(self):
        for ticket in self:
            ticket.kanban_state_label = {
                'normal': ticket.legend_normal, 'done': ticket.legend_done, 'blocked': ticket.legend_blocked,
            }.get(ticket.kanban_state) or ''

    @api.depends('partner_id')
    def _compute_partner_info(self):
        for ticket in self.filtered('partner_id'):
            ticket.partner_name = ticket.partner_id.name
            ticket.partner_email = ticket.partner_id.email or ticket.partner_email
            ticket.partner_phone = ticket.partner_id.phone or ticket.partner_phone

    def _compute_partner_ticket_count(self):
        partners = self.commercial_partner_id
        data = dict(self.with_context(active_test=False)._read_group(
            [('commercial_partner_id', 'in', partners.ids)], ['commercial_partner_id'], ['__count']))
        for ticket in self:
            ticket.partner_ticket_count = data.get(ticket.commercial_partner_id, 0)

    @api.depends('assign_date', 'close_date')
    def _compute_hours(self):
        for ticket in self:
            start = ticket.create_date or fields.Datetime.now()
            ticket.assign_hours = ((ticket.assign_date - start).total_seconds() / 3600) if ticket.assign_date else 0
            ticket.close_hours = ((ticket.close_date - start).total_seconds() / 3600) if ticket.close_date else 0

    def _compute_open_hours(self):
        now = fields.Datetime.now()
        for ticket in self:
            end = ticket.close_date or now
            ticket.open_hours = int((end - ticket.create_date).total_seconds() // 3600) if ticket.create_date else 0

    def _compute_access_url(self):
        super()._compute_access_url()
        for ticket in self:
            ticket.access_url = f'/my/tickets/{ticket.id}'

    @api.depends('name', 'ticket_ref')
    def _compute_display_name(self):
        for ticket in self:
            ticket.display_name = f'{ticket.name} ({ticket.ticket_ref})' if ticket.ticket_ref else ticket.name

    # ------------------------------------------------------------------
    # create / write
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        now = fields.Datetime.now()
        Sequence = self.env['ir.sequence'].sudo()
        teams = self.env['runodoo.helpdesk.team'].browse(
            {v['team_id'] for v in vals_list if v.get('team_id')})
        assignees = teams._determine_user_to_assign()
        for vals in vals_list:
            vals.setdefault('ticket_ref', Sequence.next_by_code('runodoo.helpdesk.ticket') or '/')
            if vals.get('team_id') and not vals.get('stage_id'):
                # explicit value so the stage's e-mail template fires on creation
                first = self.env['runodoo.helpdesk.team'].browse(vals['team_id']).stage_ids[:1]
                if first:
                    vals['stage_id'] = first.id
            if vals.get('team_id') and not vals.get('user_id'):
                user = assignees.get(vals['team_id'])
                if user:
                    vals['user_id'] = user.id
            if vals.get('user_id'):
                vals['assign_date'] = now
            if vals.get('partner_email') and not vals.get('partner_id'):
                partner = self._partner_from_contact(vals.get('partner_name'), vals['partner_email'],
                                                     vals.get('partner_phone'))
                if partner:
                    vals['partner_id'] = partner.id
        tickets = super().create(vals_list)
        for ticket in tickets.filtered('partner_id'):
            ticket.message_subscribe(partner_ids=ticket.partner_id.ids)
        return tickets

    @api.model
    def _partner_from_contact(self, name, email, phone=None):
        """Existing partner by e-mail, else a new contact (like an e-mail gateway would)."""
        Partner = self.env['res.partner'].sudo()
        partner = Partner.search([('email', '=ilike', email)], limit=1)
        if not partner:
            partner = Partner.create({'name': name or email, 'email': email, 'phone': phone})
        return partner

    def write(self, vals):
        now = fields.Datetime.now()
        if vals.get('user_id'):
            unassigned = self.filtered(lambda t: not t.assign_date)
            if unassigned:
                super(HelpdeskTicket, unassigned).write({'assign_date': now})
        if 'stage_id' in vals:
            vals['date_last_stage_update'] = now
            if 'kanban_state' not in vals:
                vals['kanban_state'] = 'normal'
            stage = self.env['runodoo.helpdesk.stage'].browse(vals['stage_id'])
            vals['close_date'] = now if stage.fold else False
        res = super().write(vals)
        if vals.get('partner_id'):
            for ticket in self:
                ticket.message_subscribe(partner_ids=ticket.partner_id.ids)
        return res

    # ------------------------------------------------------------------
    # mail
    # ------------------------------------------------------------------
    def _track_template_parameters(self, tracked_fields):
        res = super()._track_template_parameters(tracked_fields)
        ticket = self[0]
        if 'stage_id' in tracked_fields and ticket.stage_id.template_id:
            res['stage_id'] = (ticket.stage_id.template_id, {
                'auto_delete_keep_log': False,
                'subtype_id': self.env['ir.model.data']._xmlid_to_res_id('mail.mt_note'),
                'email_layout_xmlid': 'mail.mail_notification_light',
            })
        return res

    def _track_log_get_default_subtype(self, track_init_values):
        self.ensure_one()
        if 'stage_id' in track_init_values:
            return self.env.ref('runodoo_helpdesk.mt_ticket_stage')
        return super()._track_log_get_default_subtype(track_init_values)

    def _creation_subtype(self):
        return self.env.ref('runodoo_helpdesk.mt_ticket_new')

    def _message_post_after_hook(self, message):
        # a customer answer on a solved / closed ticket re-opens it
        if message.author_id and message.author_id in self.partner_id \
                and message.message_type in ('comment', 'email'):
            for ticket in self.filtered(lambda t: t.stage_id.fold):
                first_open = ticket.team_id.stage_ids.filtered(lambda s: not s.fold)[:1]
                if first_open:
                    ticket.stage_id = first_open
        return super()._message_post_after_hook(message)

    @api.model
    def message_new(self, msg_dict, custom_values=None):
        values = dict(custom_values or {})
        values.setdefault('name', msg_dict.get('subject') or self.env._('No subject'))
        values.setdefault('channel', 'email')
        values.setdefault('partner_email', msg_dict.get('email_from'))
        values.setdefault('partner_id', msg_dict.get('author_id'))
        return super().message_new(msg_dict, custom_values=values)

    # ------------------------------------------------------------------
    # actions
    # ------------------------------------------------------------------
    def action_assign_to_me(self):
        self.write({'user_id': self.env.uid})

    def action_open_partner_tickets(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('runodoo_helpdesk.action_ticket_all')
        action['domain'] = [('commercial_partner_id', '=', self.commercial_partner_id.id)]
        action['context'] = {'active_test': False}
        return action
