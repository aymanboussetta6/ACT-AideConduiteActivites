from odoo import api, fields, models
from odoo.addons.telecom_project.models.telecom_project_budget_line import BUDGET_NATURES
from odoo.exceptions import UserError

CONFIRMED_STATES = ('purchase',)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    telecom_agency_id = fields.Many2one('telecom.agency', string='Agence', compute='_compute_telecom_affair',
                                        store=True, index=True)
    telecom_cost_center_id = fields.Many2one(
        'telecom.cost.center', string='Centre de coûts', compute='_compute_telecom_affair', store=True,
        readonly=False, index=True,
        help="Celui de l'affaire ; à choisir pour un achat hors affaire (frais généraux).")
    telecom_is_affair = fields.Boolean(string="Achat d'affaire", compute='_compute_telecom_affair', store=True)
    telecom_cost_nature = fields.Selection(
        BUDGET_NATURES, string='Nature de coût', compute='_compute_telecom_cost_nature', store=True, readonly=False,
        help='Proposée selon le fournisseur ; reprise par les lignes, qui peuvent la préciser.')

    @api.depends('project_id.telecom_affair_type', 'project_id.agency_id', 'project_id.cost_center_id')
    def _compute_telecom_affair(self):
        for order in self:
            project = order.project_id
            if project.telecom_affair_type:
                order.telecom_is_affair = True
                order.telecom_agency_id = project.agency_id
                order.telecom_cost_center_id = project.cost_center_id
            else:
                # Achat hors affaire : centre de coûts choisi par l'acheteur.
                order.telecom_is_affair = False
                order.telecom_agency_id = False
                order.telecom_cost_center_id = order.telecom_cost_center_id

    @api.depends('partner_id.telecom_is_subcontractor', 'partner_id.commercial_partner_id.telecom_is_subcontractor')
    def _compute_telecom_cost_nature(self):
        for order in self:
            partner = order.partner_id
            if partner.telecom_is_subcontractor or partner.commercial_partner_id.telecom_is_subcontractor:
                order.telecom_cost_nature = 'subcontracting'
            elif not order.telecom_cost_nature or order.telecom_cost_nature == 'subcontracting':
                order.telecom_cost_nature = 'purchases'
            else:
                order.telecom_cost_nature = order.telecom_cost_nature

    def _telecom_purchase_error(self):
        self.ensure_one()
        project = self.project_id
        if project and project.telecom_affair_type:
            if project.telecom_state in ('closed', 'cancelled'):
                return self.env._('%(order)s : l’affaire %(affair)s est clôturée ou annulée.',
                                  order=self.name, affair=project.display_name)
        elif not self.telecom_cost_center_id:
            return self.env._(
                '%(order)s : rattacher la commande à une affaire ou, pour un achat hors affaire, à un centre de coûts.',
                order=self.name)
        return False

    def _confirmation_error_message(self):
        return super()._confirmation_error_message() or self._telecom_purchase_error()

    def write(self, vals):
        if {'project_id', 'telecom_cost_center_id'} & set(vals):
            confirmed = self.filtered(lambda order: order.state in CONFIRMED_STATES)
            for order in confirmed:
                if ('project_id' in vals and vals['project_id'] != order.project_id.id) or (
                        'telecom_cost_center_id' in vals
                        and vals['telecom_cost_center_id'] != order.telecom_cost_center_id.id):
                    raise UserError(self.env._(
                        '%(order)s est confirmée : son affaire et son centre de coûts ne changent plus (annuler et '
                        'refaire la commande).', order=order.name))
        return super().write(vals)


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    telecom_project_id = fields.Many2one(related='order_id.project_id', store=True, index=True, string='Affaire')
    telecom_agency_id = fields.Many2one(related='order_id.telecom_agency_id', store=True, index=True,
                                        string='Agence')
    telecom_cost_nature = fields.Selection(
        BUDGET_NATURES, string='Nature de coût', compute='_compute_telecom_cost_nature', store=True,
        readonly=False)

    @api.depends('order_id.telecom_cost_nature')
    def _compute_telecom_cost_nature(self):
        for line in self:
            line.telecom_cost_nature = line.order_id.telecom_cost_nature

    @api.depends('order_id.telecom_cost_center_id')
    def _compute_analytic_distribution(self):
        super()._compute_analytic_distribution()
        # Achat hors affaire : imputation au centre de coûts choisi (RG-07).
        for line in self.filtered(lambda l_: not l_.display_type and not l_.order_id.project_id
                                  and l_.order_id.telecom_cost_center_id):
            account = line.order_id.telecom_cost_center_id.analytic_account_id
            if not account:
                continue
            distribution = line.analytic_distribution or {}
            accounts = self.env['account.analytic.account'].browse(
                [int(a) for key in distribution for a in key.split(',')])
            if account.root_plan_id in accounts.root_plan_id:
                continue
            line.analytic_distribution = {
                f'{key},{account.id}': pct for key, pct in distribution.items()
            } if distribution else {str(account.id): 100}
