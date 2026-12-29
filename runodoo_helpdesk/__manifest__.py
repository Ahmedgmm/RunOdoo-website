{
    'name': 'Helpdesk',
    'version': '20.0.1.0.0',
    'category': 'Services/Helpdesk',
    'sequence': 110,
    'summary': 'Support tickets: teams, stages, auto-assignment and a customer portal',
    'description': """
Helpdesk for Odoo Community
===========================
- Teams with members and automatic assignment (round robin or balanced)
- Tickets with stages, priority, tags, types, kanban state and chatter
- Overview dashboard per team, kanban / list / pivot / graph / calendar / activity views
- Stage e-mail templates (acknowledgement, solved)
- Customer portal: /my/tickets (list, ticket page with chat, new ticket form)
""",
    'author': 'Run Odoo',
    'license': 'LGPL-3',
    'depends': ['mail', 'portal', 'website'],
    'data': [
        'security/helpdesk_security.xml',
        'security/ir.access.csv',
        'data/helpdesk_data.xml',
        'data/mail_template_data.xml',
        'data/portal_entry_data.xml',
        'views/helpdesk_stage_views.xml',
        'views/helpdesk_tag_views.xml',
        'views/helpdesk_ticket_type_views.xml',
        'views/helpdesk_ticket_views.xml',
        'views/helpdesk_team_views.xml',
        'views/res_partner_views.xml',
        'views/menus.xml',
        'views/portal_templates.xml',
    ],
    'assets': {
        'web.assets_backend': ['runodoo_helpdesk/static/src/scss/helpdesk.scss'],
    },
    'installable': True,
    'application': True,
}
