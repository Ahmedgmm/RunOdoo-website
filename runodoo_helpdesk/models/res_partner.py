from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    helpdesk_ticket_count = fields.Integer('Tickets', compute='_compute_helpdesk_ticket_count')

    def _compute_helpdesk_ticket_count(self):
        data = dict(self.env['runodoo.helpdesk.ticket'].with_context(active_test=False)._read_group(
            [('commercial_partner_id', 'in', self.commercial_partner_id.ids)],
            ['commercial_partner_id'], ['__count']))
        for partner in self:
            partner.helpdesk_ticket_count = data.get(partner.commercial_partner_id, 0)

    def action_open_helpdesk_tickets(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('runodoo_helpdesk.action_ticket_all')
        action['domain'] = [('commercial_partner_id', '=', self.commercial_partner_id.id)]
        action['context'] = {'default_partner_id': self.id, 'active_test': False}
        return action
