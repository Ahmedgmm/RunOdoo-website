from odoo import api, fields, models
from odoo.fields import Domain


class HelpdeskTeam(models.Model):
    _name = 'runodoo.helpdesk.team'
    _description = 'Helpdesk Team'
    _inherit = ['mail.thread']
    _order = 'sequence, name'

    def _default_stage_ids(self):
        Stage = self.env['runodoo.helpdesk.stage']
        return Stage.search([('team_ids', '=', False)]) or Stage.search([])

    name = fields.Char(required=True, translate=True, tracking=True)
    description = fields.Html(translate=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    color = fields.Integer('Color')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    member_ids = fields.Many2many(
        'res.users', 'runodoo_helpdesk_team_user_rel', 'team_id', 'user_id', string='Members',
        domain=[('share', '=', False)], default=lambda self: self.env.user)
    assign_method = fields.Selection([
        ('manual', 'Manually'),
        ('randomly', 'Each member gets the same number of tickets'),
        ('balanced', 'Each member has the same number of open tickets'),
    ], 'Assignment', default='manual', required=True, tracking=True,
        help="Round robin among the members, or to the member with the fewest open tickets.")
    stage_ids = fields.Many2many(
        'runodoo.helpdesk.stage', 'runodoo_helpdesk_stage_team_rel', 'team_id', 'stage_id', string='Stages',
        default=_default_stage_ids)
    use_portal = fields.Boolean('Customers can pick it on the portal', default=True)
    ticket_ids = fields.One2many('runodoo.helpdesk.ticket', 'team_id', 'Tickets')

    # dashboard counters
    open_ticket_count = fields.Integer('Open tickets', compute='_compute_ticket_counts')
    unassigned_ticket_count = fields.Integer('Unassigned', compute='_compute_ticket_counts')
    urgent_ticket_count = fields.Integer('Urgent', compute='_compute_ticket_counts')
    blocked_ticket_count = fields.Integer('Blocked', compute='_compute_ticket_counts')
    my_ticket_count = fields.Integer('My tickets', compute='_compute_ticket_counts')
    closed_today_count = fields.Integer('Closed today', compute='_compute_ticket_counts')

    def _open_domain(self):
        return Domain('team_id', 'in', self.ids) & Domain('stage_id.fold', '=', False)

    @api.depends_context('uid')
    def _compute_ticket_counts(self):
        Ticket = self.env['runodoo.helpdesk.ticket']
        base = self._open_domain()

        def counts(domain):
            return dict(Ticket._read_group(base & Domain(domain), ['team_id'], ['__count']))

        open_ = counts([])
        unassigned = counts([('user_id', '=', False)])
        urgent = counts([('priority', '=', '3')])
        blocked = counts([('kanban_state', '=', 'blocked')])
        mine = counts([('user_id', '=', self.env.uid)])
        today = fields.Datetime.to_string(fields.Datetime.now().replace(hour=0, minute=0, second=0))
        closed = dict(Ticket._read_group(
            [('team_id', 'in', self.ids), ('stage_id.fold', '=', True), ('close_date', '>=', today)],
            ['team_id'], ['__count']))
        for team in self:
            team.open_ticket_count = open_.get(team, 0)
            team.unassigned_ticket_count = unassigned.get(team, 0)
            team.urgent_ticket_count = urgent.get(team, 0)
            team.blocked_ticket_count = blocked.get(team, 0)
            team.my_ticket_count = mine.get(team, 0)
            team.closed_today_count = closed.get(team, 0)

    # ------------------------------------------------------------------
    # assignment
    # ------------------------------------------------------------------
    def _determine_user_to_assign(self):
        """Return {team_id: user} for teams that assign automatically."""
        result = {}
        Ticket = self.env['runodoo.helpdesk.ticket'].sudo()
        for team in self:
            members = team.member_ids.filtered('active')
            if team.assign_method == 'manual' or not members:
                result[team.id] = self.env['res.users']
                continue
            if team.assign_method == 'randomly':
                # round robin: the member whose last ticket of this team is the oldest (or who has none)
                last = dict(Ticket.with_context(active_test=False)._read_group(
                    [('team_id', '=', team.id), ('user_id', 'in', members.ids)], ['user_id'], ['id:max']))
                user = min(members, key=lambda u: (last.get(u, 0), u.id))
            else:
                open_counts = dict(Ticket._read_group(
                    [('team_id', '=', team.id), ('user_id', 'in', members.ids), ('stage_id.fold', '=', False)],
                    ['user_id'], ['__count']))
                user = min(members, key=lambda u: (open_counts.get(u, 0), u.id))
            result[team.id] = user
        return result

    # ------------------------------------------------------------------
    # actions (overview dashboard)
    # ------------------------------------------------------------------
    def _action_tickets(self, extra_domain=None, name=None):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('runodoo_helpdesk.action_ticket_team')
        action['domain'] = list(Domain('team_id', '=', self.id) & Domain(extra_domain or []))
        action['context'] = {'default_team_id': self.id, 'search_default_open': 1}
        action['display_name'] = name or self.name
        return action

    def action_view_open(self):
        return self._action_tickets()

    def action_view_unassigned(self):
        return self._action_tickets([('user_id', '=', False)], self.env._('%s: unassigned', self.name))

    def action_view_urgent(self):
        return self._action_tickets([('priority', '=', '3')], self.env._('%s: urgent', self.name))

    def action_view_blocked(self):
        return self._action_tickets([('kanban_state', '=', 'blocked')], self.env._('%s: blocked', self.name))

    def action_view_mine(self):
        return self._action_tickets([('user_id', '=', self.env.uid)], self.env._('%s: my tickets', self.name))

    @api.model_create_multi
    def create(self, vals_list):
        teams = super().create(vals_list)
        for team in teams.filtered(lambda t: not t.stage_ids):
            team.stage_ids = self._default_stage_ids()
        return teams
