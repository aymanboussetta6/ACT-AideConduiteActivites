from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Affaires existantes : compte analytique du centre de coûts porté sur l'affaire (RG-07)."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    affairs = env['project.project'].with_context(active_test=False).search([('telecom_affair_type', '!=', False)])
    affairs._telecom_sync_cost_center_analytic()
