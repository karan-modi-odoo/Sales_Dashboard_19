# -*- coding: utf-8 -*-

from odoo import _, api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # Delivery Status Fields
    delivery_status = fields.Selection([
        ('no', 'No Delivery'),
        ('pending', 'Pending'),
        ('done', 'Done'),
    ], string='Delivery Status', compute='_compute_delivery_status', store=True)

    is_partially_delivered = fields.Boolean(
        string='Partially Delivered',
        compute='_compute_delivery_status',
        store=True,
        help='Some deliveries are done, some are still pending'
    )

    is_late_delivery = fields.Boolean(
        string='Late Delivery',
        compute='_compute_delivery_status',
        store=True,
        help='Deliveries not done and past scheduled date'
    )

    is_waiting_stock = fields.Boolean(
        string='Waiting for Stock',
        compute='_compute_delivery_status',
        store=True,
        help='Deliveries waiting for stock availability'
    )

    is_returned = fields.Boolean(
        string='Has Returns',
        compute='_compute_delivery_status',
        store=True,
        help='Order has return pickings'
    )

    is_backordered = fields.Boolean(
        string='Has Backorders',
        compute='_compute_delivery_status',
        store=True,
        help='Order has backorder pickings'
    )

    # Payment Status Fields
    is_partially_paid = fields.Boolean(
        string='Partially Paid',
        compute='_compute_payment_status',
        store=True,
        help='Order has invoices with partial payment'
    )

    is_overdue_payment = fields.Boolean(
        string='Overdue Payment',
        compute='_compute_payment_status',
        store=True,
        help='Order has unpaid invoices past due date'
    )

    @api.depends('picking_ids', 'picking_ids.state', 'picking_ids.scheduled_date',
                 'picking_ids.picking_type_code', 'picking_ids.backorder_id')
    def _compute_delivery_status(self):
        today = fields.Date.today()
        for order in self:
            pickings = order.picking_ids
            outgoing_pickings = pickings.filtered(lambda p: p.picking_type_code == 'outgoing')

            # delivery_status
            if not outgoing_pickings:
                order.delivery_status = 'no'
            elif all(p.state in ('done', 'cancel') for p in outgoing_pickings):
                order.delivery_status = 'done'
            else:
                order.delivery_status = 'pending'

            # is_partially_delivered - some done, some still pending
            done_pickings = outgoing_pickings.filtered(lambda p: p.state == 'done')
            pending_pickings = outgoing_pickings.filtered(lambda p: p.state not in ('done', 'cancel'))
            order.is_partially_delivered = bool(done_pickings and pending_pickings)

            # is_late_delivery - pickings not done and past scheduled_date
            late_pickings = outgoing_pickings.filtered(
                lambda p: p.state not in ('done', 'cancel') and
                          p.scheduled_date and
                          p.scheduled_date.date() < today
            )
            order.is_late_delivery = bool(late_pickings)

            # is_waiting_stock - pickings in waiting or confirmed state
            waiting_pickings = outgoing_pickings.filtered(
                lambda p: p.state in ('waiting', 'confirmed')
            )
            order.is_waiting_stock = bool(waiting_pickings)

            # is_returned - has incoming pickings (returns)
            return_pickings = pickings.filtered(
                lambda p: p.picking_type_code == 'incoming' and p.state != 'cancel'
            )
            order.is_returned = bool(return_pickings)

            # is_backordered - has backorder pickings
            backorder_pickings = outgoing_pickings.filtered(lambda p: p.backorder_id)
            order.is_backordered = bool(backorder_pickings)

    @api.depends('invoice_ids', 'invoice_ids.payment_state', 'invoice_ids.invoice_date_due',
                 'invoice_ids.state', 'invoice_ids.move_type')
    def _compute_payment_status(self):
        today = fields.Date.today()
        for order in self:
            invoices = order.invoice_ids.filtered(
                lambda i: i.state == 'posted' and i.move_type == 'out_invoice'
            )

            # is_partially_paid
            partial_invoices = invoices.filtered(lambda i: i.payment_state == 'partial')
            order.is_partially_paid = bool(partial_invoices)

            # is_overdue_payment - unpaid invoices past due date
            overdue_invoices = invoices.filtered(
                lambda i: i.payment_state not in ('paid', 'reversed', 'in_payment') and
                          i.invoice_date_due and
                          i.invoice_date_due < today
            )
            order.is_overdue_payment = bool(overdue_invoices)

    @api.model
    def retrieve_dashboard(self):
        """ This function returns the values to populate the custom dashboard in
            the sale order views.
        """
        self.browse().check_access('read')

        result = {
            'global': {
                'draft': {'all': 0, 'priority': 0},
                'confirmed': {'all': 0, 'priority': 0},
                'to_invoice': {'all': 0, 'priority': 0},
                'pending_deliveries': {'all': 0, 'priority': 0},
                'partially_paid': {'all': 0},
                'overdue_payments': {'all': 0},
                'partially_delivered': {'all': 0},
                'late_delivery': {'all': 0},
                'waiting_stock': {'all': 0},
                'cancelled': {'all': 0},
                'returned': {'all': 0},
                'backordered': {'all': 0},
                'otd': 0,
                'days_to_order': 0,
            },
            'my': {
                'draft': {'all': 0, 'priority': 0},
                'confirmed': {'all': 0, 'priority': 0},
                'to_invoice': {'all': 0, 'priority': 0},
                'pending_deliveries': {'all': 0, 'priority': 0},
                'partially_paid': {'all': 0},
                'overdue_payments': {'all': 0},
                'partially_delivered': {'all': 0},
                'late_delivery': {'all': 0},
                'waiting_stock': {'all': 0},
                'cancelled': {'all': 0},
                'returned': {'all': 0},
                'backordered': {'all': 0},
                'otd': 0,
                'days_to_order': 0,
            },
        }

        def _update(key, dict_to_update, group):
            for user_id, count in group:
                my = user_id == self.env.user
                dict_to_update['global'][key]['all'] += count
                if not my:
                    continue
                if key in dict_to_update['my']:
                    dict_to_update['my'][key]['all'] += count

        # Common parameters
        groupby = ['user_id']
        aggregate = ['id:count_distinct']

        # ===== Primary KPIs =====
        quotation_draft_domain = [('state', '=', 'draft')]
        quotation_draft_group = self.env['sale.order']._read_group(
            quotation_draft_domain, groupby, aggregate)
        _update('draft', result, quotation_draft_group)

        confirmed_domain = [('state', '=', 'sale')]
        confirmed_group = self.env['sale.order']._read_group(
            confirmed_domain, groupby, aggregate)
        _update('confirmed', result, confirmed_group)

        to_invoice_domain = [('invoice_status', '=', 'to invoice')]
        to_invoice_group = self.env['sale.order']._read_group(
            to_invoice_domain, groupby, aggregate)
        _update('to_invoice', result, to_invoice_group)

        pending_deliveries_domain = [('delivery_status', '=', 'pending')]
        pending_deliveries_group = self.env['sale.order']._read_group(
            pending_deliveries_domain, groupby, aggregate)
        _update('pending_deliveries', result, pending_deliveries_group)

        # ===== Payment & Delivery KPIs =====
        partially_paid_domain = [('is_partially_paid', '=', True)]
        partially_paid_group = self.env['sale.order']._read_group(
            partially_paid_domain, groupby, aggregate)
        _update('partially_paid', result, partially_paid_group)

        overdue_domain = [('is_overdue_payment', '=', True)]
        overdue_group = self.env['sale.order']._read_group(
            overdue_domain, groupby, aggregate)
        _update('overdue_payments', result, overdue_group)

        partially_delivered_domain = [('is_partially_delivered', '=', True)]
        partially_delivered_group = self.env['sale.order']._read_group(
            partially_delivered_domain, groupby, aggregate)
        _update('partially_delivered', result, partially_delivered_group)

        late_delivery_domain = [('is_late_delivery', '=', True)]
        late_delivery_group = self.env['sale.order']._read_group(
            late_delivery_domain, groupby, aggregate)
        _update('late_delivery', result, late_delivery_group)

        # ===== Other Status KPIs =====
        waiting_stock_domain = [('is_waiting_stock', '=', True)]
        waiting_stock_group = self.env['sale.order']._read_group(
            waiting_stock_domain, groupby, aggregate)
        _update('waiting_stock', result, waiting_stock_group)

        cancelled_domain = [('state', '=', 'cancel')]
        cancelled_group = self.env['sale.order']._read_group(
            cancelled_domain, groupby, aggregate)
        _update('cancelled', result, cancelled_group)

        returned_domain = [('is_returned', '=', True)]
        returned_group = self.env['sale.order']._read_group(
            returned_domain, groupby, aggregate)
        _update('returned', result, returned_group)

        backordered_domain = [('is_backordered', '=', True)]
        backordered_group = self.env['sale.order']._read_group(
            backordered_domain, groupby, aggregate)
        _update('backordered', result, backordered_group)

        # ===== OTD (On Time Delivery) =====
        # % of confirmed orders where all outgoing pickings are done and not late
        confirmed_orders = self.env['sale.order'].search([('state', '=', 'sale')])
        if confirmed_orders:
            on_time = confirmed_orders.filtered(
                lambda o: o.delivery_status == 'done' and not o.is_late_delivery
            )
            result['global']['otd'] = round((len(on_time) / len(confirmed_orders)) * 100, 0)

        # My OTD
        my_confirmed = confirmed_orders.filtered(lambda o: o.user_id == self.env.user)
        if my_confirmed:
            my_on_time = my_confirmed.filtered(
                lambda o: o.delivery_status == 'done' and not o.is_late_delivery
            )
            result['my']['otd'] = round((len(my_on_time) / len(my_confirmed)) * 100, 0)

        # ===== Days to Order =====
        # Avg days between order creation date and confirmation date
        # Using date_order vs create_date for confirmed orders
        confirmed_with_dates = confirmed_orders.filtered(lambda o: o.date_order and o.create_date)
        if confirmed_with_dates:
            total_days = sum(
                (o.date_order.date() - o.create_date.date()).days
                for o in confirmed_with_dates
            )
            result['global']['days_to_order'] = round(total_days / len(confirmed_with_dates), 2)

        my_confirmed_dates = confirmed_with_dates.filtered(lambda o: o.user_id == self.env.user)
        if my_confirmed_dates:
            my_total_days = sum(
                (o.date_order.date() - o.create_date.date()).days
                for o in my_confirmed_dates
            )
            result['my']['days_to_order'] = round(my_total_days / len(my_confirmed_dates), 2)

        return result
