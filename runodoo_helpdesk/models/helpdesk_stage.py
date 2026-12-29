from odoo import fields, models


class HelpdeskStage(models.Model):
    _name = 'runodoo.helpdesk.stage'
    _description = 'Helpdesk Stage'
    _order = 'sequence, id'

    def _default_team_ids(self):
        team_id = self.env.context.get('default_team_id')
        return [(4, team_id)] if team_id else []

    name = fields.Char(required=True, translate=True)
    description = fields.Text(translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    fold = fields.Boolean(
        'Folded / closed', help="Folded in the kanban view. Tickets in a folded stage count as closed.")
    team_ids = fields.Many2many(
        'runodoo.helpdesk.team', 'runodoo_helpdesk_stage_team_rel', 'stage_id', 'team_id', string='Teams',
        default=_default_team_ids)
    template_id = fields.Many2one(
        'mail.template', 'E-mail template', domain="[('model', '=', 'runodoo.helpdesk.ticket')]",
        help="Sent to the customer when a ticket reaches this stage.")
    legend_blocked = fields.Char('Red label', default=lambda s: s.env._('Blocked'), translate=True, required=True)
    legend_done = fields.Char('Green label', default=lambda s: s.env._('Ready'), translate=True, required=True)
    legend_normal = fields.Char('Grey label', default=lambda s: s.env._('In progress'), translate=True,
                                required=True)
