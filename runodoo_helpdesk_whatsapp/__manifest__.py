{
    'name': 'Helpdesk WhatsApp + AI',
    'version': '20.0.1.2.0',
    'category': 'Services/Helpdesk',
    'summary': 'WhatsApp support: AI spots support requests, opens tickets and follows up',
    'description': """
WhatsApp channel for the Helpdesk (through runodoo_wa_gateway).

- Each new WhatsApp conversation is read by the AI (Claude): a support request opens a ticket (channel
  WhatsApp, type / team picked by the AI, problem summarized); unknown numbers get a new contact.
- Later messages from the same number go to the open ticket's chatter; support replies in the chatter
  go back on WhatsApp (attachments too).
- Follow-up: status updates on stage changes, reminders while the ticket waits for the customer,
  a confirmation question when it is solved (the customer's answer keeps it solved or re-opens it).
- Humans can always take over: "Take over" on the ticket or the chat stops automatic messages.
- Without an API key the module still works: every new conversation opens a ticket and the messages
  use fixed texts.

AI provider: Claude (package ``anthropic``) or any OpenAI-compatible API such as NVIDIA (package ``openai``); both in requirements.txt.
""",
    'author': 'Run Odoo',
    'license': 'LGPL-3',
    'depends': ['runodoo_helpdesk', 'runodoo_wa_gateway'],
    'data': [
        'security/ir.access.csv',
        'data/helpdesk_wa_data.xml',
        'views/helpdesk_ai_views.xml',
        'views/helpdesk_ticket_views.xml',
        'views/helpdesk_stage_views.xml',
        'views/wa_chat_views.xml',
    ],
    'installable': True,
    'auto_install': False,
}
