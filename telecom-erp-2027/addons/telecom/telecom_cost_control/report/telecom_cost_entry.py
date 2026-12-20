from odoo import fields, models, tools
from odoo.addons.telecom_project.models.telecom_project_budget_line import BUDGET_NATURES

COST_SOURCES = [
    ('timesheet', 'Pointage validé'),
    ('purchase', 'Commande d’achat confirmée'),
    ('bill', 'Facture fournisseur validée'),
]


class TelecomCostEntry(models.Model):
    """Coûts consolidés (lecture seule), calculés à partir des pièces d'origine, jamais ressaisis.

    * main-d'œuvre : pointages d'affaires validés, au coût horaire figé (engagé et réel) ;
    * commandes d'achat confirmées, hors taxes, en devise de la société (engagé) ;
    * factures et avoirs fournisseurs validés (réel).
    Une ligne sans affaire ni centre de coûts est un coût non affecté.
    """
    _name = 'telecom.cost.entry'
    _description = 'Coûts consolidés'
    _auto = False
    _order = 'date desc, id desc'

    source = fields.Selection(COST_SOURCES, string='Origine', readonly=True)
    date = fields.Date(string='Date', readonly=True)
    company_id = fields.Many2one('res.company', string='Société', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id', string='Devise')
    project_id = fields.Many2one('project.project', string='Affaire', readonly=True)
    agency_id = fields.Many2one('telecom.agency', string='Agence', readonly=True)
    cost_center_id = fields.Many2one('telecom.cost.center', string='Centre de coûts', readonly=True)
    nature = fields.Selection(BUDGET_NATURES, string='Nature', readonly=True)
    amount = fields.Monetary(string='Montant HT', readonly=True)
    quantity = fields.Float(string='Quantité', readonly=True)
    employee_id = fields.Many2one('hr.employee', string='Employé', readonly=True)
    partner_id = fields.Many2one('res.partner', string='Fournisseur', readonly=True)
    purchase_order_id = fields.Many2one('purchase.order', string='Commande d’achat', readonly=True)
    move_id = fields.Many2one('account.move', string='Facture fournisseur', readonly=True)
    is_committed = fields.Boolean(string='Engagé', readonly=True)
    is_actual = fields.Boolean(string='Réel', readonly=True)
    is_unassigned = fields.Boolean(string='Non affecté', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(f"""
            CREATE OR REPLACE VIEW {self._table} AS (
                SELECT l.id * 10 + 1 AS id, 'timesheet' AS source, l.date, l.company_id, l.project_id,
                       l.telecom_agency_id AS agency_id, l.telecom_cost_center_id AS cost_center_id,
                       'labor' AS nature, -l.amount AS amount, l.unit_amount AS quantity, l.employee_id,
                       NULL::integer AS partner_id, NULL::integer AS purchase_order_id, NULL::integer AS move_id,
                       TRUE AS is_committed, TRUE AS is_actual, FALSE AS is_unassigned
                  FROM account_analytic_line l
                 WHERE l.telecom_is_affair AND l.telecom_state = 'validated'
                UNION ALL
                SELECT pol.id * 10 + 2, 'purchase', COALESCE(po.date_approve, po.date_order)::date, po.company_id,
                       po.project_id, po.telecom_agency_id, po.telecom_cost_center_id,
                       COALESCE(pol.telecom_cost_nature, 'purchases'),
                       pol.price_subtotal / COALESCE(NULLIF(po.currency_rate, 0), 1), pol.product_qty, NULL,
                       po.partner_id, po.id, NULL, TRUE, FALSE,
                       po.project_id IS NULL AND po.telecom_cost_center_id IS NULL
                  FROM purchase_order_line pol
                  JOIN purchase_order po ON po.id = pol.order_id
                 WHERE po.state = 'purchase' AND pol.display_type IS NULL
                UNION ALL
                SELECT aml.id * 10 + 3, 'bill', aml.date, aml.company_id, am.telecom_project_id,
                       COALESCE(am.telecom_agency_id, po.telecom_agency_id),
                       COALESCE(po.telecom_cost_center_id, pp.cost_center_id),
                       COALESCE(pol.telecom_cost_nature,
                                CASE WHEN rp.telecom_is_subcontractor THEN 'subcontracting' ELSE 'purchases' END),
                       aml.balance, aml.quantity, NULL, am.commercial_partner_id, po.id, am.id, FALSE, TRUE,
                       am.telecom_project_id IS NULL AND po.telecom_cost_center_id IS NULL
                  FROM account_move_line aml
                  JOIN account_move am ON am.id = aml.move_id
                  LEFT JOIN purchase_order_line pol ON pol.id = aml.purchase_line_id
                  LEFT JOIN purchase_order po ON po.id = pol.order_id
                  LEFT JOIN project_project pp ON pp.id = am.telecom_project_id
                  LEFT JOIN res_partner rp ON rp.id = am.commercial_partner_id
                 WHERE am.state = 'posted' AND am.move_type IN ('in_invoice', 'in_refund')
                   AND aml.display_type = 'product'
            )
        """)
