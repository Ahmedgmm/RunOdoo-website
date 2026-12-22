import re

from odoo.tests import HttpCase, tagged
from odoo.tools import file_path


@tagged('post_install', '-at_install')
class TestHome(HttpCase):
    """The Business page (/) and the Developer page (/developers)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Product = cls.env['product.template']
        Product.search([('oh_plan', '!=', False)]).write({'sale_ok': False})
        plan = {'type': 'service', 'oh_plan': 'business', 'oh_workers': 4, 'oh_storage_gb': 25, 'oh_projects': 3,
                'oh_production': True, 'oh_backup_days': 14, 'oh_highlight': True,
                'oh_features': 'Free SSL\nPriority e-mail support\nYour own domains'}
        Product.create({**plan, 'name': 'Business', 'list_price': 1750, 'oh_period': 'month'})
        Product.create({**plan, 'name': 'Business yearly', 'list_price': 17500, 'oh_period': 'year'})

    def test_plans_are_the_live_products(self):
        for path in ('/', '/developers'):
            page = self.url_open(path).text
            for text in ('data-month="1,750"', 'data-year="17,500"', '25 GB', '14 days', 'Yearly, 2 months free',
                         'Most popular', 'Priority', '/web/signup?redirect=%2Fmy%2Fplatform'):
                self.assertIn(text, page, (path, text))

    def test_discount(self):
        self.env['ir.config_parameter'].sudo().set_str('runodoo_platform.discount_percent', '40')
        website = self.env.ref('base.default_website')
        self.assertEqual(website._runodoo_plan_facts()[0]['month'], '1,050')
        self.assertIn('40% off', website._runodoo_plan_terms()['offer'])

    def test_no_plans(self):
        self.env['product.template'].search([('oh_plan', '!=', False)]).write({'sale_ok': False})
        for path in ('/', '/developers'):
            self.assertEqual(self.url_open(path).status_code, 200, path)

    def test_links(self):
        home, dev = self.url_open('/').text, self.url_open('/developers').text
        self.assertIn('data-door="developers"', home)
        self.assertIn('data-door="business"', dev)
        for page in (home, dev):
            for href in ('/web/signup', '/web/login', '/contactus', '/pricing', '/returns-and-refunds',
                         '/terms-and-conditions'):
                self.assertIn(f'href="{href}"', page)
            self.assertIn('Odoo is a trademark of Odoo S.A.', page)
            for path in set(re.findall(r'/website_runodoo/static/[\w./-]+', page)):
                file_path(path.lstrip('/'))     # raises when a linked file is missing

    def test_only_promises_what_exists(self):
        """Not built: the add-on wizard, own domains, WhatsApp. The backup timer is not at 3:00."""
        for path in ('/', '/developers'):
            page = self.url_open(path).text
            for text in ('3:00', 'guide installs', 'technical skills', 'Installing', 'own domains', 'WhatsApp'):
                self.assertNotIn(text, page, (path, text))

    def test_styles_stay_on_their_page(self):
        for path in ('/pricing', '/contactus', '/web/login', '/web/signup', '/terms-and-conditions'):
            page = self.url_open(path).text
            self.assertNotIn('/static/src/lilac/', page, path)
            self.assertNotIn('#ro-', page, path)     # sections of the old home page

    def test_seo(self):
        home = self.url_open('/').text
        self.assertIn('Odoo hosting that grows with you | Runodoo</title>', home)
        self.assertNotIn('This is the homepage of the website', home)
        self.assertIn('social-business.jpg', home)
        dev = self.url_open('/developers').text
        self.assertEqual(dev.count('property="og:title"'), 1)
        self.assertEqual(dev.count('name="description"'), 1)
