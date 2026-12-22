from odoo import api, models
from odoo.tools import BinaryBytes, file_open

FAVICON = 'website_runodoo/static/src/img/favicon.png'
LOGO = 'website_runodoo/static/src/img/runodoo-logo.png'
SOCIAL_IMAGE = '/website_runodoo/static/src/lilac/social-business.jpg'
REPORT_BRANDING = '2'   # bump to re-apply _runodoo_apply_report_branding on the next upgrade


class Website(models.Model):
    _inherit = 'website'

    @api.model
    def _runodoo_apply_branding(self):
        """Set the Runodoo favicon + logo on the default website, and allow free sign-up.

        Called from data/website_data.xml on every install/upgrade. A <record> can't do it:
        base.default_website is a noupdate record, so upgrades silently skip it.
        """
        website = self.env.ref('base.default_website', raise_if_not_found=False) or self.search([], limit=1)
        if not website:
            return
        with file_open(FAVICON, 'rb') as f:
            favicon = f.read()
        with file_open(LOGO, 'rb') as f:
            logo = f.read()
        if website.name in (False, '', 'My Website'):
            website.name = 'Runodoo'   # browser tab titles: "Pricing | Runodoo"
        website.write({
            'favicon': BinaryBytes(favicon, filename='favicon.png'),
            'logo': BinaryBytes(logo, filename='runodoo-logo.png'),
            'auth_signup_uninvited': 'b2c',   # free sign-up on /web/signup: the trial starts there
        })
        self._runodoo_apply_report_branding(website.company_id)
        self._runodoo_apply_home_seo()

    @api.model
    def _runodoo_apply_home_seo(self):
        """Title, description and social picture of the home page. Only fills blanks and Odoo's own placeholder text,
        so anything written in Website → Optimize SEO stays."""
        for page in self.env['website.page'].search([('url', '=', '/')]):
            vals = {}
            if not page.website_meta_title:
                vals['website_meta_title'] = 'Odoo hosting that grows with you | Runodoo'
            if page.website_meta_description in (False, '', 'This is the homepage of the website'):
                vals['website_meta_description'] = (
                    'Odoo hosting with nightly backups, a staging copy and help by e-mail. Community Plus, or your own '
                    'Odoo Enterprise subscription. Try it free, no card needed.')
            if not page.website_meta_og_img:
                vals['website_meta_og_img'] = SOCIAL_IMAGE
            if vals:
                page.write(vals)

    @api.model
    def _runodoo_apply_report_branding(self, company):
        """Invoices / documents: Runodoo logo, layout and colours on the website's company.

        Applied once per REPORT_BRANDING version (a config parameter remembers it), so later changes made in
        Settings → Document Layout survive module upgrades. Name/website/footer only fill blanks or defaults.
        """
        icp = self.env['ir.config_parameter'].sudo()
        if not company or icp.get_str('website_runodoo.report_branding') == REPORT_BRANDING:
            return
        with file_open(LOGO, 'rb') as f:
            logo = f.read()
        vals = {
            'logo': BinaryBytes(logo, filename='runodoo-logo.png'),
            'external_report_layout_id': self.env.ref('website_runodoo.external_layout_runodoo').id,
            'primary_color': '#0b3558',
            'secondary_color': '#006bff',
            'report_tables_id': 'light',
            'paperformat_id': self.env.ref('website_runodoo.paperformat_runodoo_a4').id,
        }
        if company.name in (False, '', 'My Company'):
            vals['name'] = 'Runodoo'
        if not company.website:
            vals['website'] = 'https://www.runodoo.online'
        if not company.report_footer or not str(company.report_footer).strip():
            vals['report_footer'] = ('Thank you for hosting with Runodoo. '
                                     'Questions about this invoice? www.runodoo.online/contactus')
        company.write(vals)
        icp.set_str('website_runodoo.report_branding', REPORT_BRANDING)

    def _runodoo_pricing(self):
        """Hosting plans for /pricing and the homepage, straight from the plan products (runodoo_platform): one card
        per plan name, its monthly price first and the yearly one beside it. Memory / CPU are never listed."""
        products = self.env['product.template'].sudo().search(
            [('oh_plan', '!=', False), ('sale_ok', '=', True)], order='sequence, list_price, id')
        cards = {}
        for p in products:
            card = cards.setdefault(p.oh_plan, {'plan': p.oh_plan, 'month': None, 'year': None})
            if not card[p.oh_period or 'month']:
                card[p.oh_period or 'month'] = p
        api = self.env['runodoo.platform.api'].sudo()
        pct = api._discount()
        out = []
        for card in cards.values():
            main = card['month'] or card['year']
            off = lambda p: p and round(p.list_price * (100 - pct) / 100, 2)  # noqa: E731
            out.append({**card, 'main': main, 'name': main.name, 'lines': main._oh_lines(),
                        'pct': pct, 'label': api._param('discount_label', 'Launch offer') if pct else '',
                        'price': off(main), 'year_price': off(card['year']) if card['month'] else None,
                        'highlight': any(p and p.oh_highlight for p in (card['month'], card['year'])),
                        'currency': main.oh_currency_id or main.currency_id})
        return out

    def _runodoo_plan_facts(self):
        """The same plans, as short facts for the Business page cards and the Developer page table."""
        money = lambda v: v and ('{:,.0f}' if abs(v - round(v)) < 0.005 else '{:,.2f}').format(v)  # noqa: E731
        plural = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"  # noqa: E731
        plans = []
        for card in self._runodoo_pricing():
            p = card['main']
            # "Priority e-mail support" → "Priority e-mail" (table) / "Priority help by e-mail" (cards)
            support = next((line.strip()[:-len(' support')] for line in (p.oh_features or '').splitlines()
                            if line.strip().lower().endswith(' support')), '')
            low = support.lower()
            help_ = ('Priority help' if 'priority' in low else 'Help') + (' by e-mail' if 'e-mail' in low else '')
            plans.append({
                'name': card['name'], 'highlight': card['highlight'], 'workers': p.oh_workers,
                'month': money(card['price']) if card['month'] else None,
                'year': money(card['year_price'] if card['month'] else card['price']) or None,
                'currency': card['currency'].symbol or card['currency'].name,
                'space': f"{p.oh_storage_gb} GB", 'branches': p.oh_staging_envs, 'team': p.oh_collaborators,
                'projects': p.oh_projects if p.oh_production else 0, 'backup_days': p.oh_backup_days,
                'support': support or '–',
                'lines': [plural(p.oh_workers, 'worker'), f"{p.oh_storage_gb} GB of space",
                          plural(p.oh_projects, 'project') if p.oh_production else 'Testing only',
                          f"Backups kept {plural(p.oh_backup_days, 'day')}"] + ([help_] if support else []),
            })
        return plans

    def _runodoo_plan_terms(self):
        """What the two pages say around the plans: trial, currency, yearly saving, offer, backup range."""
        cards = self._runodoo_pricing()
        months = {round(c['year_price'] / c['price'], 2) for c in cards if c['month'] and c['year'] and c['price']}
        free = 12 - months.pop() if len(months) == 1 and all(c['month'] and c['year'] for c in cards) else 0
        days = [c['main'].oh_backup_days for c in cards if c['main'].oh_backup_days]
        cur = cards and cards[0]['currency']
        return {
            'trial': self._runodoo_trial_days(),
            'currency': cur and (f"{cur.full_name}s" if cur.full_name else cur.name) or '',
            'yearly': any(c['year'] for c in cards) and any(c['month'] for c in cards),
            'yearly_label': f"Yearly, {free:g} months free" if free > 1 and free == int(free) else 'Yearly',
            'offer': f"{cards[0]['label']}: {cards[0]['pct']:g}% off every plan" if cards and cards[0]['pct'] else '',
            'backup_days': (f"{min(days)} to {max(days)}" if min(days) != max(days) else f"{days[0]}") if days else '',
        }

    def _runodoo_trial_days(self):
        return self.env['runodoo.platform.api'].sudo()._int_param('trial_days', 15)
