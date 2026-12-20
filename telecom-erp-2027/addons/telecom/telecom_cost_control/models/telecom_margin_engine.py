from collections import defaultdict
from datetime import timedelta

from odoo import fields, models

# États où la production a passé le contrôle interne (« CA produit »).
PRODUCED_STATES = ('validated', 'submitted', 'accepted', 'billable', 'invoiced')

ALERTS = [
    ('alert_budget_overrun', 'Dépassement de budget'),
    ('alert_negative_margin', 'Marge négative'),
    ('alert_unbilled', 'Production acceptée non facturée'),
    ('alert_billing_delay', 'Retard de facturation'),
    ('alert_excessive_hours', 'Pointages excessifs'),
    ('alert_unpaid', 'Factures clients échues non réglées'),
]

MONETARY_KEYS = (
    'ordered', 'produced', 'accepted', 'invoiced', 'paid', 'to_invoice', 'remaining_to_invoice', 'overdue',
    'budget_initial', 'budget_current', 'cost_labor', 'cost_subcontracting', 'cost_purchases', 'cost_other',
    'cost_committed', 'cost_actual', 'margin_initial', 'margin_budget', 'margin_accepted', 'margin_actual',
    'budget_gap',
)


class TelecomMarginEngine(models.AbstractModel):
    """Règles de calcul des marges, centralisées : l'affaire, les photographies et les tableaux de bord les
    utilisent toutes (cahier des charges § 10). Montants hors taxes en devise de la société, sauf l'encaissé (TTC).

    * CA commandé : commandes clients confirmées ; CA produit : production validée en interne ou au-delà ;
      CA accepté : production acceptée par le client ; CA facturé : factures validées moins avoirs.
    * Coûts engagés : main-d'œuvre validée + commandes d'achat confirmées ; coûts réels : main-d'œuvre validée +
      factures fournisseurs validées.
    * Marge initiale = commandé - budget initial ; marge budgétée actualisée = commandé - budget révisé ;
      marge sur production acceptée = accepté - coûts engagés ; marge réelle = facturé - coûts réels ;
      écart au budget = budget révisé - coûts engagés (négatif : dépassement) ; reste à facturer = commandé - facturé.
    """
    _name = 'telecom.margin.engine'
    _description = 'Moteur de calcul des marges'

    def _compute(self, projects):
        """{id de l'affaire: {indicateur: valeur}} pour des affaires (droits ignorés : à exposer avec des groupes)."""
        projects = projects.sudo().filtered('telecom_affair_type')
        if not projects:
            return {}
        # Les coûts consolidés et les heures par semaine sont des vues SQL : les écritures en attente doivent être
        # en base avant de les lire.
        self.env.flush_all()
        costs = self._cost_figures(projects)
        produced = dict(self.env['telecom.production'].sudo()._read_group(
            [('project_id', 'in', projects.ids), ('state', 'in', PRODUCED_STATES)],
            ['project_id'], ['amount_validated:sum']))
        late = self._late_billing(projects)
        excessive = self._excessive_hours(projects)
        result = {}
        for project in projects:
            cost = costs[project.id]
            values = {
                'ordered': project.telecom_ordered_amount,
                'produced': produced.get(project, 0.0),
                'accepted': project.telecom_production_accepted,
                'invoiced': project.telecom_invoiced,
                'paid': project.telecom_paid,
                'to_invoice': project.telecom_production_to_invoice,
                'overdue': project.telecom_overdue,
                'budget_initial': project.telecom_budget_initial,
                'budget_current': project.telecom_budget_current,
                'cost_labor': cost['labor'],
                'cost_subcontracting': cost['subcontracting'],
                'cost_purchases': cost['purchases'],
                'cost_other': cost['other'],
                'cost_committed': cost['committed'],
                'cost_actual': cost['actual'],
                'limits': project.telecom_margin_limits or '',
            }
            values['remaining_to_invoice'] = values['ordered'] - values['invoiced']
            values['margin_initial'] = values['ordered'] - values['budget_initial']
            values['margin_budget'] = values['ordered'] - values['budget_current']
            values['margin_accepted'] = values['accepted'] - values['cost_committed']
            values['margin_actual'] = values['invoiced'] - values['cost_actual']
            values['margin_accepted_rate'] = (values['margin_accepted'] / values['accepted'] * 100
                                              if values['accepted'] else 0.0)
            values['budget_gap'] = values['budget_current'] - values['cost_committed']
            values.update({
                'alert_budget_overrun': values['budget_current'] > 0 and values['budget_gap'] < 0,
                'alert_negative_margin': values['margin_accepted'] < 0
                                         or (values['margin_budget'] < 0 and bool(values['budget_current'])),
                'alert_unbilled': values['to_invoice'] > 0,
                'alert_billing_delay': project.id in late,
                'alert_excessive_hours': project.id in excessive,
                'alert_unpaid': values['overdue'] > 0,
            })
            values['alerts'] = ' ; '.join(label for key, label in ALERTS if values[key])
            result[project.id] = values
        return result

    def _cost_figures(self, projects):
        figures = defaultdict(lambda: defaultdict(float))
        groups = self.env['telecom.cost.entry'].sudo()._read_group(
            [('project_id', 'in', projects.ids)], ['project_id', 'nature', 'is_committed', 'is_actual'],
            ['amount:sum'])
        for project, nature, committed, actual, amount in groups:
            figure = figures[project.id]
            if committed:
                figure['committed'] += amount
                key = nature if nature in ('labor', 'subcontracting', 'purchases') else 'other'
                figure[key] += amount
            if actual:
                figure['actual'] += amount
        return figures

    def _late_billing(self, projects):
        """Affaires dont une production acceptée attend sa facture depuis plus que le délai de la société."""
        late = set()
        productions = self.env['telecom.production'].sudo().search([
            ('project_id', 'in', projects.ids), ('state', 'in', ('accepted', 'billable')),
            ('acceptance_date', '!=', False)])
        today = fields.Date.context_today(self)
        for production in productions:
            company = production.company_id or self.env.company
            if production.acceptance_date < today - timedelta(days=company.telecom_billing_delay_days):
                late.add(production.project_id.id)
        return late

    def _excessive_hours(self, projects):
        """Affaires pointées par un employé sur une semaine au-delà du maximum hebdomadaire de la société."""
        lines = self.env['account.analytic.line'].sudo().search([
            ('project_id', 'in', projects.ids), ('telecom_is_affair', '=', True),
            ('telecom_state', '!=', 'rejected')])
        if not lines:
            return set()
        maximum = self.env.company.telecom_max_weekly_hours
        weeks = self.env['telecom.timesheet.week'].sudo().search([
            ('employee_id', 'in', lines.employee_id.ids), ('hours', '>', maximum)])
        heavy = {(week.employee_id.id, week.week_start) for week in weeks}
        return {line.project_id.id for line in lines
                if (line.employee_id.id, line.date - timedelta(days=line.date.weekday())) in heavy}

    def _unassigned_costs(self, company=None):
        """Total des coûts sans affaire ni centre de coûts (à affecter)."""
        self.env.flush_all()
        domain = [('is_unassigned', '=', True)]
        if company:
            domain.append(('company_id', '=', company.id))
        return sum(self.env['telecom.cost.entry'].sudo().search(domain).mapped('amount'))
