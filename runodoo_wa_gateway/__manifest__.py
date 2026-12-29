{
    'name': 'WhatsApp Gateway (RunOdoo)',
    'version': '20.0.1.0.0',
    'category': 'Productivity/Discuss',
    'summary': 'WhatsApp through the RunOdoo shared gateway: connect by QR, chats, send and receive',
    'description': """
WhatsApp client for the RunOdoo shared gateway (Evolution API behind the platform's WA proxy).

- The platform writes the settings into odoo.conf (``wa_gateway_url``, ``wa_gateway_token``,
  ``wa_gateway_webhook_secret``, ``wa_gateway_webhook_path``); users never type them.
- WhatsApp > Connection: Connect (QR), Check, Log out.
- WhatsApp > Chats: one chat per number with its messages; reply from the chat.
- Webhook for ``messages.upsert`` and ``connection.update``. Other modules hook into
  ``runodoo.wa.chat._wa_on_message``.

Unofficial (WhatsApp Web): the number can be banned. Use a spare business number, no bulk sending.
""",
    'author': 'Run Odoo',
    'license': 'LGPL-3',
    'depends': ['mail'],
    'data': [
        'security/wa_security.xml',
        'security/ir.access.csv',
        'data/wa_data.xml',
        'views/wa_account_views.xml',
        'views/wa_chat_views.xml',
        'views/menus.xml',
    ],
    'installable': True,
    'application': True,
}
