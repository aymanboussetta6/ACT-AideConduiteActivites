from odoo import fields, models

FINANCE_GROUPS = 'telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance'

# Champs de l'affaire calculés par le moteur de marge : {champ de l'affaire: indicateur du moteur}.
ENGINE_FIELDS = {
    'telecom_produced': 'produced',
    'telecom_remaining_to_invoice': 'remaining_to_invoice',
    'telecom_cost_committed': 'cost_committed',
    'telecom_cost_actual': 'cost_actual',
    'telecom_margin_budget': 'margin_budget',
    'telecom_margin_accepted': 'margin_accepted',
    'telecom_margin_accepted_rate': 'margin_accepted_rate',
    'telecom_margin_actual': 'margin_actual',
    'telecom_budget_gap': 'budget_gap',
    'telecom_alerts': 'alerts',
}


def _engine_field(field_type, string, **kwargs):
    if field_type is fields.Monetary:
        kwargs['currency_field'] = 'telecom_currency_id'
    return field_type(string=string, compute='_compute_telecom_cost_control', compute_sudo=True,
                      groups=FINANCE_GROUPS, **kwargs)


class ProjectProject(models.Model):
    _inherit = 'project.project'

    telecom_produced = _engine_field(fields.Monetary, 'CA produit HT',
                                     help='Production validée en interne, transmise, acceptée ou facturée.')
    telecom_remaining_to_invoice = _engine_field(fields.Monetary, 'Reste à facturer HT',
                                                 help='Montant commandé - facturé.')
    telecom_cost_committed = _engine_field(fields.Monetary, 'Coûts engagés',
                                           help="Main-d'œuvre validée + commandes d'achat confirmées.")
    telecom_cost_actual = _engine_field(fields.Monetary, 'Coûts réels',
                                        help="Main-d'œuvre validée + factures fournisseurs validées.")
    telecom_margin_budget = _engine_field(fields.Monetary, 'Marge budgétée actualisée')
    telecom_margin_accepted = _engine_field(fields.Monetary, 'Marge sur production acceptée',
                                            help='Production acceptée - coûts engagés.')
    telecom_margin_accepted_rate = _engine_field(fields.Float, 'Taux de marge sur production acceptée (%)')
    telecom_margin_actual = _engine_field(fields.Monetary, 'Marge réelle', help='Facturé - coûts réels.')
    telecom_budget_gap = _engine_field(fields.Monetary, 'Écart au budget',
                                       help='Budget révisé - coûts engagés ; négatif : dépassement.')
    telecom_alerts = _engine_field(fields.Char, 'Alertes')
    telecom_snapshot_ids = fields.One2many('telecom.margin.snapshot', 'project_id', string='Photographies de marge',
                                           groups=FINANCE_GROUPS)

    def _compute_telecom_cost_control(self):
        figures = self.env['telecom.margin.engine']._compute(self)
        for project in self:
            values = figures.get(project.id, {})
            for fname, key in ENGINE_FIELDS.items():
                project[fname] = values.get(key, '' if fname == 'telecom_alerts' else 0.0)

    def _telecom_margin_limit_items(self):
        """Règle absolue 7 : produire ou facturer sans aucun coût enregistré donne une marge flatteuse."""
        items = super()._telecom_margin_limit_items()
        project_id = self._origin.id or self.id
        if isinstance(project_id, int) and (self.telecom_production_accepted or self.telecom_invoiced):
            self.env.flush_all()
            cost = self.env['telecom.margin.engine']._cost_figures(self)[project_id]
            if not cost['committed'] and not cost['actual']:
                items.append(self.env._('aucun coût enregistré (pointages validés, achats, factures fournisseurs) : '
                                        'marges sur coûts surestimées'))
        return items

    def action_telecom_take_snapshot(self):
        self.env['telecom.margin.snapshot']._take(self)
        return self.action_telecom_open_snapshots()

    def action_telecom_open_snapshots(self):
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Historique des marges'),
            'res_model': 'telecom.margin.snapshot',
            'view_mode': 'list,graph,form',
            'domain': [('project_id', 'in', self.ids)],
        }
