import re

from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged


class HelpdeskCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.agent1 = new_test_user(cls.env, 'hd_agent1', groups='runodoo_helpdesk.group_helpdesk_user')
        cls.agent2 = new_test_user(cls.env, 'hd_agent2', groups='runodoo_helpdesk.group_helpdesk_user')
        cls.manager = new_test_user(cls.env, 'hd_manager', groups='runodoo_helpdesk.group_helpdesk_manager')
        Stage = cls.env['runodoo.helpdesk.stage']
        cls.s_new = Stage.create({'name': 'N', 'sequence': 1})
        cls.s_doing = Stage.create({'name': 'D', 'sequence': 2})
        cls.s_done = Stage.create({'name': 'S', 'sequence': 3, 'fold': True})
        cls.team = cls.env['runodoo.helpdesk.team'].create({
            'name': 'Test team', 'member_ids': [(6, 0, (cls.agent1 | cls.agent2).ids)],
            'stage_ids': [(6, 0, (cls.s_new | cls.s_doing | cls.s_done).ids)],
        })
        cls.customer = cls.env['res.partner'].create({'name': 'Customer', 'email': 'cust@example.com'})

    def _ticket(self, **kw):
        return self.env['runodoo.helpdesk.ticket'].create({
            'name': 'Help', 'team_id': self.team.id, 'partner_id': self.customer.id, **kw})


class TestHelpdesk(HelpdeskCase):

    def test_ref_stage_and_follower(self):
        t = self._ticket()
        self.assertTrue(t.ticket_ref.startswith('T-'))
        self.assertEqual(t.stage_id, self.s_new)
        self.assertIn(self.customer, t.message_partner_ids)
        self.assertIn(t.ticket_ref, t.display_name)

    def test_manual_assign(self):
        t = self._ticket()
        self.assertFalse(t.user_id)
        t.with_user(self.agent1).action_assign_to_me()
        self.assertEqual(t.user_id, self.agent1)
        self.assertTrue(t.assign_date)

    def test_round_robin(self):
        self.team.assign_method = 'randomly'
        users = [self._ticket().user_id for _ in range(4)]
        self.assertEqual(users[0] | users[1], self.agent1 | self.agent2)
        self.assertNotEqual(users[0], users[1])
        self.assertEqual(users[2], users[0])
        self.assertEqual(users[3], users[1])

    def test_balanced(self):
        self.team.assign_method = 'balanced'
        self._ticket(user_id=self.agent1.id)
        self._ticket(user_id=self.agent1.id)
        self.assertEqual(self._ticket().user_id, self.agent2)

    def test_close_and_reopen(self):
        t = self._ticket()
        t.stage_id = self.s_done
        self.assertTrue(t.close_date)
        t.message_post(body='still broken', author_id=self.customer.id, message_type='comment')
        self.assertEqual(t.stage_id, self.s_new)
        self.assertFalse(t.close_date)

    def test_dashboard_counts(self):
        self._ticket(priority='3')
        self._ticket(user_id=self.agent1.id)
        done = self._ticket()
        done.stage_id = self.s_done
        self.team.invalidate_recordset()
        self.assertEqual(self.team.open_ticket_count, 2)
        self.assertEqual(self.team.unassigned_ticket_count, 1)
        self.assertEqual(self.team.urgent_ticket_count, 1)
        self.assertEqual(self.team.closed_today_count, 1)
        self.assertEqual(self.team.with_user(self.agent1).my_ticket_count, 1)

    def test_stage_template_mail(self):
        tmpl = self.env.ref('runodoo_helpdesk.mail_template_ticket_solved')
        self.s_done.template_id = tmpl
        t = self._ticket()
        t.stage_id = self.s_done
        self.env.flush_all()
        self.env.cr.precommit.run()
        t.invalidate_recordset()
        msgs = t.message_ids.filtered(lambda m: 'is solved' in (m.body or ''))
        self.assertTrue(msgs, [(m.message_type, m.subtype_id.name, m.body) for m in t.message_ids])

    def test_received_mail_on_create(self):
        self.s_new.template_id = self.env.ref('runodoo_helpdesk.mail_template_ticket_received')
        t = self._ticket()
        self.env.flush_all()
        self.env.cr.precommit.run()
        t.invalidate_recordset()
        self.assertTrue(t.message_ids.filtered(lambda m: 'We received your request' in (m.body or '')))

    def test_partner_from_email(self):
        t = self.env['runodoo.helpdesk.ticket'].create({
            'name': 'x', 'team_id': self.team.id, 'partner_name': 'New Guy', 'partner_email': 'new@example.com'})
        self.assertEqual(t.partner_id.email, 'new@example.com')

    def test_portal_access(self):
        portal = new_test_user(self.env, 'hd_portal', groups='base.group_portal', email='p@example.com')
        mine = self._ticket(partner_id=portal.partner_id.id)
        other = self._ticket()
        visible = self.env['runodoo.helpdesk.ticket'].with_user(portal).search([])
        self.assertIn(mine, visible)
        self.assertNotIn(other, visible)


@tagged('post_install', '-at_install')
class TestHelpdeskPortal(HttpCase):

    def test_portal_pages(self):
        portal = new_test_user(self.env, 'hd_portal2', password='hd_portal2', groups='base.group_portal',
                               email='p2@example.com')
        self.authenticate('hd_portal2', 'hd_portal2')
        res = self.url_open('/my/tickets/new')
        self.assertEqual(res.status_code, 200)
        ttype = self.env.ref('runodoo_helpdesk.type_billing')
        res = self.url_open('/my/tickets/new', data={
            'csrf_token': http_csrf(self), 'name': 'Invoice wrong', 'description': 'line 1\nline 2',
            'ticket_type_id': str(ttype.id),
        })
        self.assertEqual(res.status_code, 200)
        ticket = self.env['runodoo.helpdesk.ticket'].search([('partner_id', '=', portal.partner_id.id)])
        self.assertEqual(len(ticket), 1)
        self.assertEqual(ticket.team_id, self.env.ref('runodoo_helpdesk.team_billing'))
        self.assertEqual(ticket.channel, 'portal')
        self.assertIn(ticket.ticket_ref, self.url_open('/my/tickets').text)
        self.assertIn('Invoice wrong', self.url_open(f'/my/tickets/{ticket.id}').text)
        res = self.url_open(f'/my/tickets/{ticket.id}/close', data={'csrf_token': http_csrf(self)})
        self.assertEqual(res.status_code, 200)
        ticket.invalidate_recordset()
        self.assertTrue(ticket.stage_id.fold)


def http_csrf(case):
    page = case.url_open('/my/tickets/new').text
    return re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
