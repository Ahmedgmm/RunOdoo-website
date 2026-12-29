from odoo import fields, models


class HelpdeskStage(models.Model):
    _inherit = 'runodoo.helpdesk.stage'

    wa_message = fields.Selection([
        ('none', 'No message'),
        ('status', 'Status update'),
        ('waiting', 'Waiting for the customer (reminders)'),
        ('confirm', 'Solved: ask the customer to confirm'),
    ], 'WhatsApp message', default='status', required=True,
        help='Automatic WhatsApp message when a WhatsApp ticket reaches this stage.')
