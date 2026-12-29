from odoo import fields, models


class HelpdeskTicketType(models.Model):
    _name = 'runodoo.helpdesk.ticket.type'
    _description = 'Helpdesk Ticket Type'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    team_id = fields.Many2one(
        'runodoo.helpdesk.team', 'Default team',
        help="Tickets of this type opened from the portal go to this team.")
    portal_visible = fields.Boolean('Customers can pick it', default=True)
