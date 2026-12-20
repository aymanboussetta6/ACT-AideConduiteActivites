from odoo import api, fields, models
from odoo.exceptions import UserError

from .telecom_margin_engine import ALERTS, MONETARY_KEYS

FINANCE_GROUPS = 'telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance'
CTX_SNAPSHOT = 'telecom_margin_snapshot'


class TelecomMarginSnapshot(models.Model):
    """Photographie des marges d'une affaire à une date : historique jamais recalculé (cahier des charges § 3.5)."""
    _name = 'telecom.margin.snapshot'
    _description = 'Photographie de marge'
    _order = 'date desc, id desc'
    _rec_name = 'project_id'

    date = fields.Date(string='Date', required=True, readonly=True, index=True)
    project_id = fields.Many2one('project.project', string='Affaire', required=True, readonly=True, index=True,
                                 ondelete='cascade')
    agency_id = fields.Many2one('telecom.agency', string='Agence', readonly=True, index=True)
    cost_center_id = fields.Many2one('telecom.cost.center', string='Centre de coûts', readonly=True)
    user_id = fields.Many2one('res.users', string='Responsable d’affaires', readonly=True, index=True)
    partner_id = fields.Many2one('res.partner', string='Client', readonly=True)
    affair_state = fields.Char(string='État de l’affaire', readonly=True)
    company_id = fields.Many2one('res.company', string='Société', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id', string='Devise')
    is_latest = fields.Boolean(string='Dernière photographie', readonly=True, index=True)

    ordered = fields.Monetary(string='CA commandé', readonly=True)
    produced = fields.Monetary(string='CA produit', readonly=True)
    accepted = fields.Monetary(string='CA accepté', readonly=True)
    invoiced = fields.Monetary(string='CA facturé', readonly=True)
    paid = fields.Monetary(string='Encaissé TTC', readonly=True)
    to_invoice = fields.Monetary(string='Production acceptée non facturée', readonly=True)
    remaining_to_invoice = fields.Monetary(string='Reste à facturer', readonly=True)
    overdue = fields.Monetary(string='Factures échues TTC', readonly=True)
    budget_initial = fields.Monetary(string='Budget initial', readonly=True)
    budget_current = fields.Monetary(string='Budget révisé', readonly=True)
    cost_labor = fields.Monetary(string='Main-d’œuvre', readonly=True)
    cost_subcontracting = fields.Monetary(string='Sous-traitance', readonly=True)
    cost_purchases = fields.Monetary(string='Achats et matériel', readonly=True)
    cost_other = fields.Monetary(string='Autres coûts', readonly=True)
    cost_committed = fields.Monetary(string='Coûts engagés', readonly=True)
    cost_actual = fields.Monetary(string='Coûts réels', readonly=True)
    margin_initial = fields.Monetary(string='Marge initiale', readonly=True)
    margin_budget = fields.Monetary(string='Marge budgétée actualisée', readonly=True)
    margin_accepted = fields.Monetary(string='Marge sur production acceptée', readonly=True)
    margin_accepted_rate = fields.Float(string='Taux de marge (%)', readonly=True, aggregator='avg')
    margin_actual = fields.Monetary(string='Marge réelle', readonly=True)
    budget_gap = fields.Monetary(string='Écart au budget', readonly=True)
    alert_budget_overrun = fields.Boolean(string='Dépassement de budget', readonly=True)
    alert_negative_margin = fields.Boolean(string='Marge négative', readonly=True)
    alert_unbilled = fields.Boolean(string='Production non facturée', readonly=True)
    alert_billing_delay = fields.Boolean(string='Retard de facturation', readonly=True)
    alert_excessive_hours = fields.Boolean(string='Pointages excessifs', readonly=True)
    alert_unpaid = fields.Boolean(string='Factures échues', readonly=True)
    has_alert = fields.Boolean(string='En alerte', readonly=True, index=True)
    alerts = fields.Char(string='Alertes', readonly=True)
    limits = fields.Char(string='Limites du calcul', readonly=True)

    @api.model
    def _take(self, projects, date=None):
        """Photographie les affaires (la précédente cesse d'être la « dernière »)."""
        date = date or fields.Date.context_today(self)
        figures = self.env['telecom.margin.engine']._compute(projects)
        if not figures:
            return self
        Snapshot = self.sudo().with_context(**{CTX_SNAPSHOT: True})
        Snapshot.search([('project_id', 'in', list(figures)), ('is_latest', '=', True)]).write({'is_latest': False})
        vals_list = []
        for project in self.env['project.project'].sudo().browse(list(figures)):
            values = figures[project.id]
            vals = {key: values[key] for key in MONETARY_KEYS}
            vals.update({key: values[key] for key, _label in ALERTS})
            vals.update({
                'date': date, 'project_id': project.id, 'agency_id': project.agency_id.id,
                'cost_center_id': project.cost_center_id.id, 'user_id': project.user_id.id,
                'partner_id': project.partner_id.id, 'company_id': (project.company_id or self.env.company).id,
                'affair_state': project._telecom_state_label(project.telecom_state),
                'margin_accepted_rate': values['margin_accepted_rate'], 'alerts': values['alerts'],
                'limits': values['limits'], 'is_latest': True,
                'has_alert': any(values[key] for key, _label in ALERTS),
            })
            vals_list.append(vals)
        return Snapshot.create(vals_list)

    @api.model
    def _cron_take(self):
        projects = self.env['project.project'].sudo().search([
            ('telecom_affair_type', '!=', False), ('telecom_state', 'in', ('in_progress', 'on_hold', 'done'))])
        self._take(projects)

    def write(self, vals):
        if not self.env.context.get(CTX_SNAPSHOT) or set(vals) != {'is_latest'}:
            raise UserError(self.env._('Une photographie de marge ne se modifie pas.'))
        return super().write(vals)

    def unlink(self):
        raise UserError(self.env._('Une photographie de marge ne se supprime pas (historique).'))
