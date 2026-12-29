from random import randint

from odoo import fields, models


class HelpdeskTag(models.Model):
    _name = 'runodoo.helpdesk.tag'
    _description = 'Helpdesk Tag'
    _order = 'name'

    name = fields.Char(required=True, translate=True)
    color = fields.Integer(default=lambda self: randint(1, 11))

    _name_uniq = models.Constraint('unique (name)', 'A tag with this name already exists.')
