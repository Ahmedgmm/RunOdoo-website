from odoo import http
from odoo.exceptions import AccessError, MissingError
from odoo.fields import Domain
from odoo.http import request
from odoo.tools import plaintext2html

from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager

TICKET = 'runodoo.helpdesk.ticket'


class HelpdeskPortal(CustomerPortal):

    def _prepare_portal_counter_values(self, counter):
        if counter == 'ticket_count':
            return TICKET, [], 'read'
        return super()._prepare_portal_counter_values(counter)

    def _ticket_searchbar(self):
        _ = request.env._
        sortings = {
            'date': {'label': _('Newest'), 'order': 'create_date desc, id desc'},
            'name': {'label': _('Subject'), 'order': 'name'},
            'stage': {'label': _('Stage'), 'order': 'stage_id, id desc'},
            'update': {'label': _('Last update'), 'order': 'write_date desc'},
        }
        filters = {
            'open': {'label': _('Open'), 'domain': [('stage_id.fold', '=', False)]},
            'closed': {'label': _('Closed'), 'domain': [('stage_id.fold', '=', True)]},
            'all': {'label': _('All'), 'domain': []},
        }
        inputs = {
            'content': {'input': 'content', 'label': _('Search in subject'), 'sequence': 10},
            'ref': {'input': 'ref', 'label': _('Search ticket number'), 'sequence': 20},
        }
        return sortings, filters, inputs

    @http.route(['/my/tickets', '/my/tickets/page/<int:page>'], type='http', auth='user', website=True)
    def portal_my_tickets(self, page=1, sortby=None, filterby=None, search=None, search_in='content', **kw):
        Ticket = request.env[TICKET]
        values = self._prepare_portal_layout_values()
        sortings, filters, inputs = self._ticket_searchbar()
        sortby = sortby if sortby in sortings else 'date'
        filterby = filterby if filterby in filters else 'open'
        domain = Domain(filters[filterby]['domain'])
        if search:
            domain &= Domain('ticket_ref' if search_in == 'ref' else 'name', 'ilike', search)

        total = Ticket.search_count(domain) if Ticket.has_access('read') else 0
        pager = portal_pager(
            url='/my/tickets', total=total, page=page, step=self._items_per_page,
            url_args={'sortby': sortby, 'filterby': filterby, 'search': search, 'search_in': search_in})
        tickets = Ticket.search(domain, order=sortings[sortby]['order'], limit=self._items_per_page,
                                offset=pager['offset']) if total else Ticket
        request.session['my_tickets_history'] = tickets.ids[:100]
        values.update({
            'tickets': tickets,
            'page_name': 'ticket',
            'pager': pager,
            'default_url': '/my/tickets',
            'searchbar_sortings': sortings,
            'searchbar_filters': filters,
            'searchbar_inputs': inputs,
            'sortby': sortby,
            'filterby': filterby,
            'search_in': search_in,
            'search': search,
        })
        return request.render('runodoo_helpdesk.portal_my_tickets', values)

    @http.route('/my/tickets/<int:ticket_id>', type='http', auth='public', website=True)
    def portal_my_ticket(self, ticket_id, access_token=None, **kw):
        try:
            ticket_sudo = self._document_check_access(TICKET, ticket_id, access_token)
        except (AccessError, MissingError):
            return request.redirect('/my')
        values = {
            'page_name': 'ticket',
            'ticket': ticket_sudo,
            'priority_labels': dict(ticket_sudo._fields['priority']._description_selection(request.env)),
            'can_close': not ticket_sudo.stage_id.fold,
        }
        values = self._get_page_view_values(ticket_sudo, access_token, values, 'my_tickets_history', False, **kw)
        return request.render('runodoo_helpdesk.portal_my_ticket', values)

    @http.route('/my/tickets/<int:ticket_id>/close', type='http', auth='public', website=True, methods=['POST'])
    def portal_close_ticket(self, ticket_id, access_token=None, **kw):
        try:
            ticket_sudo = self._document_check_access(TICKET, ticket_id, access_token)
        except (AccessError, MissingError):
            return request.redirect('/my')
        closed = ticket_sudo.team_id.stage_ids.filtered('fold')[:1]
        if closed and not ticket_sudo.stage_id.fold:
            ticket_sudo.stage_id = closed
            ticket_sudo.message_post(
                body=request.env._('Closed by the customer.'),
                author_id=request.env.user.partner_id.id if not request.env.user._is_public() else False,
                message_type='notification', subtype_xmlid='mail.mt_note')
        return request.redirect(ticket_sudo.get_portal_url())

    # ------------------------------------------------------------------
    # new ticket
    # ------------------------------------------------------------------
    def _new_ticket_values(self, **kw):
        Team = request.env['runodoo.helpdesk.team'].sudo()
        Type = request.env['runodoo.helpdesk.ticket.type'].sudo()
        return {
            'page_name': 'ticket_new',
            'ticket_types': Type.search([('portal_visible', '=', True)]),
            'teams': Team.search([('use_portal', '=', True)]),
            'error': {},
            'form': kw,
        }

    @http.route('/my/tickets/new', type='http', auth='user', website=True, methods=['GET'])
    def portal_new_ticket(self, **kw):
        values = self._prepare_portal_layout_values()
        values.update(self._new_ticket_values(**kw))
        return request.render('runodoo_helpdesk.portal_new_ticket', values)

    def _prepare_ticket_vals(self, form, ticket_type, team):
        partner = request.env.user.partner_id
        return {
            'name': form['name'].strip()[:200],
            'description': plaintext2html(form.get('description') or ''),
            'ticket_type_id': ticket_type.id or False,
            'team_id': team.id,
            'partner_id': partner.id,
            'channel': 'panel' if form.get('channel') == 'panel' else 'portal',
            'priority': '2' if form.get('urgent') else '0',
        }

    @http.route('/my/tickets/new', type='http', auth='user', website=True, methods=['POST'])
    def portal_new_ticket_submit(self, **form):
        values = self._prepare_portal_layout_values()
        values.update(self._new_ticket_values(**form))
        error = {}
        if not (form.get('name') or '').strip():
            error['name'] = request.env._('Please write a short subject.')
        ticket_type = values['ticket_types'].filtered(lambda t: str(t.id) == form.get('ticket_type_id'))
        team = ticket_type.team_id if ticket_type.team_id.use_portal else values['teams'][:1]
        if not team:
            error['team'] = request.env._('No support team is open on the website yet.')
        if error:
            values['error'] = error
            return request.render('runodoo_helpdesk.portal_new_ticket', values)
        ticket = request.env[TICKET].sudo().create(self._prepare_ticket_vals(form, ticket_type, team))
        files = request.httprequest.files.getlist('attachments')
        Attachment = request.env['ir.attachment'].sudo()
        attachments = Attachment
        for f in files[:5]:
            data = f.read()
            if f.filename and data and len(data) <= 10 * 1024 * 1024:
                attachments |= Attachment.create(
                    {'name': f.filename, 'raw': data, 'res_model': TICKET, 'res_id': ticket.id})
        if attachments:
            ticket.message_post(
                body=request.env._('Files from the customer'), attachment_ids=attachments.ids,
                author_id=request.env.user.partner_id.id, message_type='comment', subtype_xmlid='mail.mt_note')
        return request.redirect(ticket.get_portal_url())
