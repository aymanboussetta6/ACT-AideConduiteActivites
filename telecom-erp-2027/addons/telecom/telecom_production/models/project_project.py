from odoo import fields, models

from .telecom_production import ACCEPTED_STATES, FINANCE_GROUPS, PENDING_STATES


class ProjectProject(models.Model):
    _inherit = 'project.project'

    telecom_production_ids = fields.One2many('telecom.production', 'project_id', string='Productions')
    telecom_production_count = fields.Integer(
        string='Déclarations', compute='_compute_telecom_production', compute_sudo=True)
    telecom_production_accepted = fields.Monetary(
        string='Production acceptée HT', currency_field='telecom_currency_id',
        compute='_compute_telecom_production', compute_sudo=True, groups=FINANCE_GROUPS,
        help='Montant validé des déclarations acceptées par le client (y compris facturables et facturées).')
    telecom_production_pending = fields.Monetary(
        string='Production en cours de validation HT', currency_field='telecom_currency_id',
        compute='_compute_telecom_production', compute_sudo=True, groups=FINANCE_GROUPS,
        help='Déclarations ni acceptées ni rejetées (montant déclaré, ou validé après contrôle).')
    telecom_production_invoiced = fields.Monetary(
        string='Production facturée HT', currency_field='telecom_currency_id',
        compute='_compute_telecom_production', compute_sudo=True, groups=FINANCE_GROUPS)
    telecom_production_to_invoice = fields.Monetary(
        string='Production acceptée non facturée HT', currency_field='telecom_currency_id',
        compute='_compute_telecom_production', compute_sudo=True, groups=FINANCE_GROUPS)

    def _compute_telecom_production(self):
        Production = self.env['telecom.production'].sudo()
        productions = Production.search([('project_id', 'in', self.ids), ('state', '!=', 'cancelled')]) \
            if self.ids else Production
        for project in self:
            mine = productions.filtered(lambda p, project=project: p.project_id == project)
            accepted = mine.filtered(lambda p: p.state in ACCEPTED_STATES)
            invoiced = mine.filtered(lambda p: p.state == 'invoiced')
            pending = mine.filtered(lambda p: p.state in PENDING_STATES)
            project.telecom_production_count = len(mine)
            project.telecom_production_accepted = sum(accepted.mapped('amount_validated'))
            project.telecom_production_invoiced = sum(invoiced.mapped('amount_validated'))
            project.telecom_production_to_invoice = (project.telecom_production_accepted
                                                     - project.telecom_production_invoiced)
            project.telecom_production_pending = sum(
                p.amount_validated if p.state in ('validated', 'submitted') else p.amount_declared for p in pending)

    def _compute_telecom_financials(self):
        super()._compute_telecom_financials()
        for project in self:
            project.telecom_margin_limits = project.telecom_margin_limits.replace(
                self.env._('production, facturation et coûts réels non encore intégrés'),
                self.env._('facturation et coûts réels non encore intégrés'))

    def action_telecom_open_productions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Production'),
            'res_model': 'telecom.production',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }
