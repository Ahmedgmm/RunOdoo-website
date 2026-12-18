{
    "name": "Payment Provider: XPay",
    "version": "20.0.1.0.0",
    "category": "Accounting/Payment Providers",
    "sequence": 350,
    "summary": "XPay (Egypt) hosted checkout: cards, Fawry and ValU.",
    "description": " ",
    "depends": ["payment"],
    "data": [
        "views/payment_provider_views.xml",
        "data/payment_provider_data.xml",
        "data/payment_method_data.xml",
    ],
    "post_init_hook": "post_init_hook",
    "uninstall_hook": "uninstall_hook",
    "author": "Run Odoo",
    "license": "LGPL-3",
}
